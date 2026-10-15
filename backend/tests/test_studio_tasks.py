from PIL import Image
from test_student1 import account, upload

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import Task, Template


def submit(client, category, **params):
    headers = account(client, 'studentC')
    photo = upload(client, headers).json()
    response = client.post('/api/tasks', headers=headers, json={
        'photo_id': photo['id'], 'route': 'cloud',
        'params': {'category': category, **params},
    })
    assert response.status_code == 200
    return client.get(f"/api/tasks/{response.json()['id']}", headers=headers).json()


def test_children_template_infers_category_and_requires_guardian_confirmation(client):
    headers = account(client, 'children-consent')
    photo = upload(client, headers).json()
    with SessionLocal() as db:
        template = Template(name='儿童自然肖像', category='children', image_path='')
        db.add(template)
        db.commit()
        template_id = template.id
    body = {'photo_id': photo['id'], 'template_id': template_id,
            'params': {'category': 'general'}}
    denied = client.post('/api/tasks', headers=headers, json=body)
    assert denied.status_code == 403
    assert '监护' in denied.json()['detail']
    body['params']['guardian_consent'] = True
    accepted = client.post('/api/tasks', headers=headers, json=body)
    assert accepted.status_code == 200
    assert accepted.json()['params']['category'] == 'children'


def test_template_cannot_be_used_under_an_unrelated_category(client):
    headers = account(client, 'category-mismatch')
    photo = upload(client, headers).json()
    with SessionLocal() as db:
        template = Template(name='职业参考', category='professional', image_path='')
        db.add(template)
        db.commit()
        template_id = template.id
    response = client.post('/api/tasks', headers=headers, json={
        'photo_id': photo['id'], 'template_id': template_id,
        'params': {'category': 'idphoto'}})
    assert response.status_code == 400


def test_unknown_cloud_result_is_not_presented_as_safe_to_retry(client, monkeypatch):
    from app.providers.cloud_client import CloudClient
    monkeypatch.setattr(settings, 'DASHSCOPE_API_KEY', 'unit-test-key')
    monkeypatch.setattr(CloudClient, '_reserve', lambda self, amount: None)
    calls = []
    def timeout(self, *args, **kwargs):
        calls.append(1)
        raise TimeoutError('private vendor response with credential')
    monkeypatch.setattr(CloudClient, '_send', timeout)
    task = submit(client, 'avatar', n=1)
    assert task['status'] == 'failed' and not task['results']
    assert '结果未知' in task['error'] and '云端记录' in task['error']
    assert 'private' not in task['error'] and 'credential' not in task['error']
    assert len(calls) == 1


def test_id_photo_exact_spec_and_backgrounds(client, monkeypatch):
    from app.services import imaging
    def matting(path):
        with SessionLocal() as db:
            assert db.query(Task).order_by(Task.id.desc()).first().mock is False
        with Image.open(path) as image:
            fg = image.convert('RGBA')
            fg.putalpha(128)
            fg.putpixel((0, 0), (0, 0, 0, 0))
            fg.save(settings.OUTPUT_DIR / 'foreground.png')
        return '/files/outputs/foreground.png', False
    monkeypatch.setattr(imaging, 'run_matting', matting)
    task = submit(client, 'idphoto', spec='small_two_inch', background='blue', n=3)
    assert task['status'] == 'done' and task['mock'] is False
    assert task['route'] == 'local'  # 证件照仅用本地抠图与合成，不调用云端模型。
    assert len(task['results']) == 3
    for path in task['results']:
        with Image.open(settings.OUTPUT_DIR / path.split('/')[-1]) as result:
            assert result.size == (390, 567)
            assert result.info['dpi'] == (300, 300)


def test_id_outfit_uses_real_cloud_edit_then_local_id_pipeline(client, monkeypatch):
    from app.providers.dashscope import DashScopeProvider
    from app.services import imaging

    monkeypatch.setattr(settings, 'DASHSCOPE_API_KEY', 'test-cloud-key')
    calls = []

    def edit(self, path, instruction, params=None):
        calls.append((instruction, params))
        output = settings.OUTPUT_DIR / 'edited_outfit_test.png'
        with Image.open(path) as image:
            image.save(output)
        return [str(output)]

    def matting(path):
        output = settings.OUTPUT_DIR / 'edited_outfit_foreground.png'
        with Image.open(path) as image:
            foreground = image.convert('RGBA')
            foreground.putalpha(128)
            foreground.putpixel((0, 0), (0, 0, 0, 0))
            foreground.save(output)
        return '/files/outputs/' + output.name, False

    monkeypatch.setattr(DashScopeProvider, 'edit_image', edit)
    monkeypatch.setattr(imaging, 'run_matting', matting)
    task = submit(client, 'idphoto', outfit='dark_suit', spec='one_inch', background='red')
    assert task['route'] == 'cloud' and task['status'] == 'done' and task['mock'] is False
    assert len(calls) == 1
    assert calls[0][1]['consent'] is True
    assert calls[0][1]['template_image'].endswith('cn-idphoto-white-suit-man.png')
    assert '只更换服装' in calls[0][0]
    with Image.open(settings.OUTPUT_DIR / task['results'][0].split('/')[-1]) as result:
        assert result.size == (295, 413) and result.info['dpi'] == (300, 300)
    assert not (settings.OUTPUT_DIR / 'edited_outfit_test.png').exists()


def test_id_outfit_requires_cloud_consent_and_live_provider(client, monkeypatch):
    headers = account(client, 'id-outfit-consent')
    photo = client.post('/api/photos/upload', headers=headers,
                        files={'file': ('photo.jpg', __import__('test_student1').FACE.read_bytes(), 'image/jpeg')},
                        data={'consent': 'true', 'local_only': 'true'}).json()
    payload = {'photo_id': photo['id'], 'route': 'cloud',
               'params': {'category': 'idphoto', 'outfit': 'white_shirt'}}
    assert client.post('/api/tasks', headers=headers, json=payload).status_code == 403

    cloud_photo = upload(client, headers).json()
    payload['photo_id'] = cloud_photo['id']
    monkeypatch.setattr(settings, 'DASHSCOPE_API_KEY', '')
    assert client.post('/api/tasks', headers=headers, json=payload).status_code == 503


def test_id_fails_honestly_if_matting_is_mock(client, monkeypatch):
    monkeypatch.setattr('app.services.imaging.run_matting', lambda path: (path, True))
    task = submit(client, 'idphoto', spec='one_inch', background='white')
    assert task['status'] == 'failed' and not task['results']


def test_id_refuses_matting_path_outside_output_route_without_deleting_file(client, monkeypatch):
    unrelated = settings.OUTPUT_DIR / 'unrelated-retained.png'
    Image.new('RGBA', (295, 413), (80, 90, 100, 128)).save(unrelated)
    original = unrelated.read_bytes()
    monkeypatch.setattr('app.services.imaging.run_matting',
                        lambda path: ('/files/uploads/unrelated-retained.png', False))
    task = submit(client, 'idphoto', spec='one_inch', background='white')
    assert task['status'] == 'failed' and not task['results']
    assert unrelated.read_bytes() == original


def test_id_photo_template_uses_local_route_without_explicit_category(client, monkeypatch):
    headers = account(client, 'id-template')
    photo = upload(client, headers).json()
    with SessionLocal() as db:
        template = Template(name='证件照参考', category='idphoto', active=True)
        db.add(template)
        db.commit()
        template_id = template.id
    monkeypatch.setattr('app.api.ai.run_task', lambda task_id: None)
    response = client.post('/api/tasks', headers=headers, json={
        'photo_id': photo['id'], 'route': 'cloud', 'template_id': template_id,
        'params': {},
    })
    assert response.status_code == 200
    task = response.json()
    assert task['route'] == 'local'
    assert task['params']['category'] == 'idphoto'
    assert task['mock'] is False


def test_scenario_instruction_and_n_reach_provider(client, monkeypatch):
    from app.providers.dashscope import DashScopeProvider
    original = DashScopeProvider.edit_image
    calls = []
    def record(self, path, instruction, params=None):
        calls.append((instruction, params))
        return original(self, path, instruction, params)
    monkeypatch.setattr(DashScopeProvider, 'edit_image', record)
    task = submit(client, 'professional', n=3)
    assert task['status'] == 'done' and len(task['results']) == 3
    assert '职业' in calls[0][0] and '身份' in calls[0][0]
    assert calls[0][1]['consent'] is True
    with SessionLocal() as db:
        assert db.get(Task, task['id']).params['category'] == 'professional'


def test_matting_result_remains_available_to_its_owner(client, monkeypatch):
    def matting(path):
        Image.new('RGBA', (512, 512), (255, 0, 0, 128)).save(settings.OUTPUT_DIR / 'mask.png')
        return '/files/outputs/mask.png', False
    monkeypatch.setattr('app.services.imaging.run_matting', matting)
    headers = account(client, 'mask-owner')
    photo = upload(client, headers).json()
    response = client.post('/api/ai/matting', headers=headers, json={'photo_id': photo['id']})
    assert response.status_code == 200
    path = response.json()['image_path']
    assert client.get(path, headers=headers).status_code == 200
    assert client.get(path).status_code == 401
