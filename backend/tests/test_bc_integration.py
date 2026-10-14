"""B/C image processing ownership and local work persistence regressions."""

from pathlib import Path

import pytest
from PIL import Image

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import Template
from app.services import imaging
from app.services.orchestrator import settings_path
from tests.test_student1 import account, upload


@pytest.mark.parametrize('endpoint,params', [
    ('beautify', {'smooth': 0, 'brightness': 20}),
    ('matting', {}),
    ('replace-background', {'color': 'blue'}),
])
def test_processed_resource_is_private_and_can_be_saved(client, monkeypatch, endpoint, params):
    # Use a deterministic foreground, without spending inference time.
    def foreground(source, **kwargs):
        with Image.open(source) as original:
            cutout = original.convert('RGBA')
            cutout.putalpha(Image.new('L', cutout.size, 120))
        return imaging._save(cutout, 'test_foreground'), False
    monkeypatch.setattr(imaging, 'run_matting', foreground)
    if endpoint == 'replace-background':
        compose = imaging.replace_background
        def background(source, **kwargs):
            path, _ = foreground(source)
            return compose(source, foreground_path=settings_path(path), **kwargs)
        monkeypatch.setattr(imaging, 'replace_background', background)
    owner = account(client, 'bc_owner')
    other = account(client, 'bc_other')
    photo = upload(client, owner).json()
    response = client.post(f'/api/ai/{endpoint}', headers=owner,
                           json={'photo_id': photo['id'], **params})
    assert response.status_code == 200, response.text
    output = response.json()
    assert client.get(output['image_path'], headers=owner).status_code == 200
    assert client.get(output['image_path'], headers=other).status_code == 404
    assert client.get(output['image_path']).status_code == 401
    assert client.post('/api/works/local', headers=other,
                       json={'processed_id': output['processed_id']}).status_code == 404
    saved = client.post('/api/works/local', headers=owner,
                        json={'processed_id': output['processed_id'], 'title': '本地成片'})
    assert saved.status_code == 200, saved.text
    assert saved.json()['image_path'] == output['image_path']
    editable = client.post(f"/api/works/{saved.json()['id']}/edit", headers=owner,
                           json=saved.json()['edit_params'])
    assert editable.status_code == 200, editable.text
    downloaded = client.get(f"/api/works/{saved.json()['id']}/download", headers=owner)
    assert downloaded.status_code == 200


def test_local_work_deletion_preserves_photo_reference(client):
    owner = account(client, 'bc_photo_reference')
    photo = upload(client, owner).json()
    output = client.post('/api/ai/beautify', headers=owner,
                         json={'photo_id': photo['id']}).json()
    saved = client.post('/api/works/local', headers=owner,
                        json={'processed_id': output['processed_id']}).json()
    assert client.delete(f"/api/works/{saved['id']}", headers=owner).status_code == 200
    assert client.get(output['image_path'], headers=owner).status_code == 200
    assert client.post('/api/works/local', headers=owner,
                       json={'processed_id': output['processed_id']}).status_code == 200


@pytest.mark.parametrize('endpoint', ['matting', 'replace-background'])
def test_local_mock_result_cannot_be_saved_as_real_work(client, monkeypatch, endpoint):
    monkeypatch.setattr(imaging, 'rembg_available', lambda: False)
    owner = account(client, 'bc_mock')
    photo = upload(client, owner).json()
    output = client.post(f'/api/ai/{endpoint}', headers=owner,
                         json={'photo_id': photo['id']}).json()
    assert output['mock'] is True
    saved = client.post('/api/works/local', headers=owner,
                        json={'processed_id': output['processed_id']})
    assert saved.status_code == 400


def test_local_save_rejects_original_and_arbitrary_paths(client):
    owner = account(client, 'bc_owner')
    photo = upload(client, owner).json()
    assert client.post('/api/works/local', headers=owner,
                       json={'processed_id': photo['id']}).status_code == 400
    assert client.post('/api/works/local', headers=owner,
                       json={'processed_id': photo['id'], 'image_path': '/files/outputs/x.png'}
                       ).status_code == 422


@pytest.mark.parametrize('category,path', [
    ('portrait', '/files/templates/background.png'),
    ('background', '/files/uploads/private.png'),
    ('background', '/files/templates/../outputs/private.png'),
    ('background', 'C:\\private.png'),
])
def test_background_template_rejects_non_background_and_unsafe_path(client, category, path):
    owner = account(client, 'bc_owner')
    photo = upload(client, owner).json()
    with SessionLocal() as db:
        template = Template(name='不允许的背景', category=category, image_path=path, active=True)
        db.add(template)
        db.commit()
        template_id = template.id
    response = client.post('/api/ai/replace-background', headers=owner,
                           json={'photo_id': photo['id'], 'template_id': template_id})
    assert response.status_code == 400, response.text


def test_background_template_accepts_public_background_asset(client, monkeypatch, tmp_path):
    monkeypatch.setattr(settings, 'TEMPLATE_DIR', tmp_path)
    monkeypatch.setattr(imaging, 'rembg_available', lambda: False, raising=False)
    Image.new('RGB', (512, 512), 'green').save(tmp_path / '背景.png')
    owner = account(client, 'bc_owner')
    photo = upload(client, owner).json()
    with SessionLocal() as db:
        template = Template(name='有效背景', category='background',
                            image_path='/files/templates/背景.png', active=True)
        db.add(template)
        db.commit()
        template_id = template.id
    response = client.post('/api/ai/replace-background', headers=owner,
                           json={'photo_id': photo['id'], 'template_id': template_id})
    assert response.status_code == 200, response.text
    assert Path(response.json()['image_path']).suffix in ('.jpg', '.png')


def test_private_asset_resolver_refuses_symlink_outside_storage(monkeypatch, tmp_path):
    outputs = tmp_path / 'outputs'
    outputs.mkdir()
    outside = tmp_path / 'private.png'
    Image.new('RGB', (20, 20), 'red').save(outside)
    try:
        (outputs / 'alias.png').symlink_to(outside)
    except OSError:
        # Windows often denies symlink creation. Exercise the same canonical
        # filesystem response while keeping file reads real.
        Image.new('RGB', (20, 20), 'red').save(outputs / 'alias.png')
        original_resolve = Path.resolve
        def resolve(path, *args, **kwargs):
            if path == outputs / 'alias.png':
                return outside
            return original_resolve(path, *args, **kwargs)
        monkeypatch.setattr(Path, 'resolve', resolve)
    monkeypatch.setattr(settings, 'OUTPUT_DIR', outputs)
    with pytest.raises(ValueError, match='路径'):
        settings_path('/files/outputs/alias.png')
