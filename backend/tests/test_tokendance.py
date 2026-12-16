import json
from pathlib import Path

import httpx
import pytest
from PIL import Image
from test_student1 import account

from app.core.config import settings
from app.providers import get_provider
from app.providers.cloud_client import CloudTaskPendingError, ModelUnavailableError

GATEWAY = 'https://tokendance.space/gateway'
RESOURCE = GATEWAY + '/resources/test_123-abc.signature'
EDIT_URL = GATEWAY + '/alibaba/api/v1/services/aigc/multimodal-generation/generation'


@pytest.fixture(autouse=True)
def tokendance(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, 'CLOUD_PROVIDER', 'tokendance')
    monkeypatch.setattr(settings, 'TOKENDANCE_API_KEY', 'test-gateway-key')
    monkeypatch.setattr(settings, 'TOKENDANCE_IMAGE_MODEL', 'qwen-image-2.1-turbo')
    monkeypatch.setattr(settings, 'DASHSCOPE_API_KEY', 'test-dashscope-key')
    monkeypatch.setattr(settings, 'DASHSCOPE_BASE_URL', 'https://dashscope.example/api/v1')
    monkeypatch.setattr(settings, 'CLOUD_QUOTA_DB', tmp_path / 'quota.db')
    monkeypatch.setattr(settings, 'CLOUD_DAILY_LIMIT', 4)
    # FastAPI TestClient 使用进程内传输。所有对外 HTTP 请求均由测试显式模拟。
    monkeypatch.setattr(httpx.HTTPTransport, 'handle_request',
                        lambda *_: pytest.fail('不应向外部服务发送请求'))


@pytest.fixture
def source(tmp_path):
    path = tmp_path / 'person.png'
    Image.new('RGB', (256, 256), 'blue').save(path)
    return path


def test_routes_require_login_and_only_show_public_cloud_settings(client):
    assert client.get('/api/tasks/routes').status_code == 401
    response = client.get('/api/tasks/routes', headers=account(client, 'gateway-user'))
    assert response.status_code == 200
    cloud = next(item for item in response.json()['routes'] if item['value'] == 'cloud')
    assert cloud == {'value': 'cloud', 'provider': 'tokendance',
                     'model': 'qwen-image-2.1-turbo', 'mock': False}
    assert 'test-gateway-key' not in response.text and 'test-dashscope-key' not in response.text


def test_edit_uses_sync_gateway_and_downloads_without_credentials(monkeypatch, source):
    requests = []

    def handle(self, request):
        requests.append(request)
        if request.method == 'POST':
            choice = {'message': {'content': [{'image': RESOURCE}]}}
            return httpx.Response(200, json={'output': {'choices': [choice]}})
        return httpx.Response(200, content=source.read_bytes())

    monkeypatch.setattr(httpx.HTTPTransport, 'handle_request', handle)
    paths = get_provider('cloud').edit_image(str(source), '职业照', {'consent': True})
    assert [(r.method, str(r.url)) for r in requests] == [('POST', EDIT_URL), ('GET', RESOURCE)]
    post, download = requests
    assert post.headers['authorization'] == 'Bearer test-gateway-key'
    assert 'x-dashscope-async' not in post.headers and 'authorization' not in download.headers
    body = json.loads(post.content)
    assert body['model'] == 'qwen-image-2.1-turbo' and body['parameters']['n'] == 1
    image, prompt = body['input']['messages'][0]['content']
    assert image['image'].startswith('data:image/png;base64,') and prompt == {'text': '职业照'}
    assert len(paths) == 1 and Path(paths[0]).parent == settings.OUTPUT_DIR
    with Image.open(paths[0]) as result:
        assert result.format == 'PNG' and result.getpixel((0, 0)) == (0, 0, 255)


@pytest.mark.parametrize('url', [
    'http://tokendance.space/gateway/resources/token',
    'https://tokendance.space.fake.test/gateway/resources/token',
    'https://user@tokendance.space/gateway/resources/token',
    'https://tokendance.space:8443/gateway/resources/token',
    GATEWAY + '/resources/', GATEWAY + '/resources/../admin',
    GATEWAY + '/resources/a%2Fb', GATEWAY + '/alibaba/api/v1/tasks/job',
])
def test_download_rejects_non_resource_urls(url):
    with pytest.raises(ValueError, match='不受信任'):
        get_provider('cloud').client.download(url)


def test_download_refuses_redirects_and_dashscope_cannot_use_gateway(monkeypatch):
    calls = []

    def redirect(self, request):
        calls.append(str(request.url))
        return httpx.Response(302, headers={'Location': 'https://other.example/image'})

    monkeypatch.setattr(httpx.HTTPTransport, 'handle_request', redirect)
    with pytest.raises(ValueError, match='下载失败'):
        get_provider('cloud').client.download(RESOURCE)
    monkeypatch.setattr(settings, 'CLOUD_PROVIDER', 'dashscope')
    with pytest.raises(ValueError, match='不受信任'):
        get_provider('cloud').client.download(RESOURCE)
    assert calls == [RESOURCE]


def test_missing_gateway_key_never_uses_dashscope(monkeypatch, source):
    monkeypatch.setattr(settings, 'TOKENDANCE_API_KEY', '  ')
    provider = get_provider('cloud')
    assert provider.mock_mode
    paths = provider.edit_image(str(source), '职业照', {'consent': True})
    assert Path(paths[0]).read_bytes() == source.read_bytes()
    assert not settings.CLOUD_QUOTA_DB.exists()


@pytest.mark.parametrize('key', ['', 'test-gateway-key'])
def test_old_dashscope_job_never_resubmitted_or_mocked(monkeypatch, source, key):
    monkeypatch.setattr(settings, 'TOKENDANCE_API_KEY', key)
    provider = get_provider('cloud')
    provider.client.resume_job = {'task_id': 'accepted', 'state': 'PENDING',
                                  'model': 'qwen-image-3.0-pro',
                                  'base_url': settings.DASHSCOPE_BASE_URL}
    with pytest.raises(CloudTaskPendingError, match='恢复原'):
        provider.edit_image(str(source), '职业照', {'consent': True})
    assert not settings.CLOUD_QUOTA_DB.exists()


def test_unavailable_model_does_not_fall_back_to_dashscope(monkeypatch, source):
    requests = []

    def unavailable(self, request):
        requests.append((str(request.url), json.loads(request.content)['model']))
        return httpx.Response(404, json={'code': 'InvalidParameter', 'message': 'Model not exist.'})

    monkeypatch.setattr(httpx.HTTPTransport, 'handle_request', unavailable)
    with pytest.raises(ModelUnavailableError):
        get_provider('cloud').edit_image(str(source), '职业照', {'consent': True})
    assert requests == [(EDIT_URL, 'qwen-image-2.1-turbo')]
