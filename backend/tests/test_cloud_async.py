import io

import httpx
import pytest
from PIL import Image
from test_studio_tasks import submit

from app.core.config import settings
from app.providers.cloud_client import CloudClient, CloudTaskPendingError


def test_qwen3_uses_image_generation_async_endpoint(monkeypatch):
    captured = {}
    def post(url, **kwargs):
        captured.update(url=url, **kwargs)
        return httpx.Response(200, json={'output': {'task_id': 'job-123', 'task_status': 'PENDING'}})
    monkeypatch.setattr('app.providers.cloud_client.httpx.post', post)
    CloudClient('unit-test-key')._send('qwen-image-3.0-pro', [], n=4)
    assert captured['url'].endswith('/services/aigc/image-generation/generation')
    assert captured['headers']['X-DashScope-Async'] == 'enable'
    assert captured['json']['parameters']['n'] == 4


def test_accepted_job_is_recorded_before_poll_and_only_submission_reserves(monkeypatch):
    client = CloudClient('unit-test-key')
    reserved, accepted = [], []
    monkeypatch.setattr(client, '_reserve', lambda n: reserved.append(n))
    monkeypatch.setattr(client, '_send', lambda *a, **kw: {
        'status_code': 200, 'output': {'task_id': 'job-123', 'task_status': 'PENDING'}})
    client.on_accepted = accepted.append
    responses = iter(['RUNNING', 'SUCCEEDED'])
    def get(url, **kwargs):
        assert accepted[0]['task_id'] == 'job-123'
        assert url.endswith('/tasks/job-123')
        return httpx.Response(200, json={'output': {'task_status': next(responses), 'choices': []}})
    monkeypatch.setattr('app.providers.cloud_client.httpx.get', get)
    monkeypatch.setattr('app.providers.cloud_client.time.sleep', lambda _: None)
    result = client.call('qwen-image-3.0-pro', [], n=4)
    assert result['output']['task_status'] == 'SUCCEEDED'
    assert reserved == [4] and accepted[-1]['state'] == 'SUCCEEDED'


@pytest.mark.parametrize('state', ['UNKNOWN', 'FAILED', 'CANCELED'])
def test_resume_handles_terminal_or_unknown_state_without_generation(monkeypatch, state):
    client = CloudClient('unit-test-key')
    client.resume_job = {'task_id': 'job-recorded', 'model': 'qwen-image-3.0-pro',
                         'base_url': settings.DASHSCOPE_BASE_URL.rstrip('/'), 'state': 'PENDING'}
    accepted = []
    client.on_accepted = accepted.append
    monkeypatch.setattr(client, '_reserve', lambda _: pytest.fail('query must not reserve'))
    monkeypatch.setattr(client, '_send', lambda *a, **kw: pytest.fail('query must not submit'))
    monkeypatch.setattr('app.providers.cloud_client.httpx.get', lambda *a, **kw:
                        httpx.Response(200, json={'output': {'task_status': state}}))
    with pytest.raises(ValueError):
        client.call('qwen-image-3.0-pro', [], n=4)
    assert ([item['state'] for item in accepted] == [state]) if state != 'UNKNOWN' else not accepted


def test_resume_refuses_changed_region_without_request(monkeypatch):
    client = CloudClient('unit-test-key')
    client.resume_job = {'task_id': 'job-recorded', 'model': 'qwen-image-3.0-pro',
                         'base_url': 'https://other-region.example/api/v1'}
    monkeypatch.setattr('app.providers.cloud_client.httpx.get', lambda *a, **kw:
                        pytest.fail('must not query another region'))
    monkeypatch.setattr(client, '_send', lambda *a, **kw: pytest.fail('must not submit'))
    with pytest.raises(CloudTaskPendingError, match='地域'):
        client.call('qwen-image-3.0-pro', [])


def test_failed_query_retries_same_owned_job_without_new_post(client, monkeypatch):
    monkeypatch.setattr(settings, 'DASHSCOPE_API_KEY', 'unit-test-key')
    sent, reserved = [], []
    def send(self, *a, **kwargs):
        sent.append(1)
        return {'status_code': 200, 'output': {'task_id': 'job-owned', 'task_status': 'PENDING'}}
    monkeypatch.setattr(CloudClient, '_send', send)
    monkeypatch.setattr(CloudClient, '_reserve', lambda self, n: reserved.append(n))
    monkeypatch.setattr('app.providers.cloud_client.httpx.get',
                        lambda *a, **kw: (_ for _ in ()).throw(httpx.ReadTimeout('private vendor data')))
    task = submit(client, 'avatar', n=1)
    assert task['status'] == 'failed'
    assert task['params']['_cloud_job']['task_id'] == 'job-owned'
    assert '重新查询' in task['error'] and 'private' not in task['error']
    stream = io.BytesIO()
    Image.new('RGB', (512, 512), 'blue').save(stream, 'PNG')
    monkeypatch.setattr(CloudClient, 'download', lambda self, url: stream.getvalue())
    def get(url, **kwargs):
        assert url.endswith('/tasks/job-owned')
        return httpx.Response(200, json={'output': {'task_status': 'SUCCEEDED', 'choices': [
            {'message': {'content': [{'image': 'https://dashscope-result.oss-cn-beijing.aliyuncs.com/result.png'}]}}
        ]}})
    monkeypatch.setattr('app.providers.cloud_client.httpx.get', get)
    token = client.post('/api/auth/login', data={'username': 'studentC', 'password': 'secret123'}).json()['access_token']
    headers = {'Authorization': 'Bearer ' + token}
    response = client.post(f"/api/tasks/{task['id']}/retry", headers=headers)
    assert response.status_code == 200, response.text
    recovered = client.get(f"/api/tasks/{response.json()['id']}", headers=headers).json()
    assert recovered['status'] == 'done' and len(recovered['results']) == 1
    assert sent == [1] and reserved == [1]


def test_client_cannot_supply_internal_cloud_job(client):
    from test_student1 import account, upload
    headers = account(client, 'job-injection')
    photo = upload(client, headers).json()
    response = client.post('/api/tasks', headers=headers, json={
        'photo_id': photo['id'], 'params': {'_cloud_job': {'task_id': 'other-user-job'}}})
    assert response.status_code == 422
