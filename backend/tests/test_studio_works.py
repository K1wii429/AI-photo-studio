import io

from PIL import Image

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import Photo, Task, Template, User


def account(client, name):
    client.post('/api/auth/register', json={'username': name, 'password': 'secret123'})
    token = client.post('/api/auth/login', data={'username': name, 'password': 'secret123'}).json()
    return {'Authorization': f"Bearer {token['access_token']}"}


def finished_task(client):
    headers = account(client, 'studio-owner')
    with SessionLocal() as db:
        user = db.query(User).filter_by(username='studio-owner').one()
        photo = Photo(user_id=user.id, filename='face.jpg', path='/files/uploads/face.jpg',
                      consent=True)
        Image.new('RGB', (512, 512), 'gray').save(settings.UPLOAD_DIR / 'face.jpg')
        db.add(photo)
        db.flush()
        results = []
        for name, color in [('red.jpg', 'red'), ('blue.jpg', 'blue')]:
            Image.new('RGB', (295, 413), color).save(settings.OUTPUT_DIR / name)
            results.append('/files/outputs/' + name)
        task = Task(user_id=user.id, photo_id=photo.id, status='done', progress=100,
                    results=results, params={'category': 'idphoto', 'n': 2})
        db.add(task)
        db.commit()
        return headers, task.id


def test_select_result_classify_rename_and_detail(client):
    headers, task_id = finished_task(client)
    response = client.post('/api/works', headers=headers,
                           json={'task_id': task_id, 'title': '蓝底证件照', 'result_index': 1})
    assert response.status_code == 200
    work = response.json()
    assert work['image_path'].endswith('blue.jpg')
    assert work['category'] == 'idphoto' and work['result_index'] == 1
    assert work['created_at']
    updated = client.put(f"/api/works/{work['id']}", headers=headers,
                         json={'title': '我的证件照', 'category': 'idphoto'})
    assert updated.status_code == 200 and updated.json()['title'] == '我的证件照'
    assert updated.json()['created_at'] == work['created_at']
    assert client.get('/api/works?category=avatar', headers=headers).json() == []
    assert client.get(f"/api/works/{work['id']}", headers=headers).json()['title'] == '我的证件照'
    assert client.post('/api/works', headers=headers,
                       json={'task_id': task_id, 'result_index': 4}).status_code == 400


def test_template_category_and_asset_follow_active_catalog(client):
    headers, task_id = finished_task(client)
    settings.TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)
    asset = settings.TEMPLATE_DIR / 'catalog-test.png'
    Image.new('RGB', (20, 20), 'blue').save(asset)
    try:
        with SessionLocal() as db:
            template = Template(name='毕业照参考', category='graduation',
                                image_path='/files/templates/catalog-test.png', active=True)
            db.add(template)
            db.flush()
            db.get(Task, task_id).template_id = template.id
            db.commit()
            template_id = template.id
        url = '/files/templates/catalog-test.png'
        assert client.get(url).status_code == 200
        assert client.get(url, headers=headers).status_code == 200
        work = client.post('/api/works', headers=headers,
                           json={'task_id': task_id, 'result_index': 1}).json()
        assert work['category'] == 'idphoto'  # Explicit task choice takes priority.
        with SessionLocal() as db:
            task = db.get(Task, task_id)
            task.params = {'n': 2}
            db.commit()
        work = client.post('/api/works', headers=headers,
                           json={'task_id': task_id, 'result_index': 1}).json()
        assert work['category'] == 'graduation'
        with SessionLocal() as db:
            db.get(Template, template_id).active = False
            db.commit()
        assert client.get(url, headers=headers).status_code == 404
    finally:
        asset.unlink(missing_ok=True)


def test_work_and_raw_assets_are_private(client):
    headers, task_id = finished_task(client)
    work = client.post('/api/works', headers=headers, json={'task_id': task_id}).json()
    stranger = account(client, 'studio-stranger')
    for suffix in ['', '/download', '/download?variant=share']:
        assert client.get(f"/api/works/{work['id']}{suffix}", headers=stranger).status_code == 404
    assert client.put(f"/api/works/{work['id']}", headers=stranger,
                      json={'title': 'stolen'}).status_code == 404
    assert client.post(f"/api/works/{work['id']}/edit", headers=stranger,
                       json={'brightness': 1.2}).status_code == 404
    for path in ['/files/uploads/face.jpg', work['image_path']]:
        assert client.get(path).status_code == 401
        assert client.get(path, headers=stranger).status_code == 404
        assert client.get(path, headers=headers).status_code == 200


def test_edit_version_download_sheet_share_and_delete(client):
    headers, task_id = finished_task(client)
    work = client.post('/api/works', headers=headers, json={'task_id': task_id}).json()
    edit = client.post(f"/api/works/{work['id']}/edit", headers=headers,
                       json={'brightness': 0.7, 'contrast': 1, 'beauty': 0.2})
    assert edit.status_code == 200
    version = edit.json()
    assert version['id'] != work['id'] and version['source_work_id'] == work['id']
    assert version['edit_params']['brightness'] == 0.7
    preview = client.post(f"/api/works/{work['id']}/preview", headers=headers,
                          json={'brightness': 0.7, 'contrast': 1, 'beauty': 0.2})
    assert preview.status_code == 200
    assert Image.open(io.BytesIO(preview.content)).size == (295, 413)
    hd = client.get(f"/api/works/{version['id']}/download", headers=headers)
    share = client.get(f"/api/works/{version['id']}/download?variant=share", headers=headers)
    sheet = client.get(f"/api/works/{version['id']}/download?variant=sheet", headers=headers)
    assert hd.status_code == share.status_code == sheet.status_code == 200
    assert hd.content != share.content
    assert Image.open(io.BytesIO(sheet.content)).size == (1795, 1205)
    assert Image.open(io.BytesIO(hd.content)).info['dpi'] == (300, 300)
    assert client.post(f"/api/works/{work['id']}/edit", headers=headers,
                       json={'brightness': 9}).status_code == 422
    assert client.delete(f"/api/works/{version['id']}", headers=headers).status_code == 200
    assert client.get(version['image_path'], headers=headers).status_code == 404
    assert client.get(work['image_path'], headers=headers).status_code == 200


def test_edit_crop_preview_version_reopen_and_reject_invalid_edges(client):
    headers, task_id = finished_task(client)
    work = client.post('/api/works', headers=headers, json={'task_id': task_id}).json()
    params = {'crop_left': 0.1, 'crop_right': 0.1, 'crop_top': 0.2, 'crop_bottom': 0.2}
    preview = client.post(f"/api/works/{work['id']}/preview", headers=headers, json=params)
    assert preview.status_code == 200
    assert Image.open(io.BytesIO(preview.content)).size == (236, 247)
    version = client.post(f"/api/works/{work['id']}/edit", headers=headers, json=params)
    assert version.status_code == 200
    saved = version.json()
    assert saved['edit_params']['crop_top'] == 0.2
    hd = client.get(f"/api/works/{saved['id']}/download", headers=headers)
    with Image.open(io.BytesIO(hd.content)) as result:
        assert result.size == (236, 247) and result.info['dpi'] == (300, 300)
    assert client.get(f"/api/works/{saved['id']}/download?variant=sheet",
                      headers=headers).status_code == 400
    reopened = client.post(f"/api/works/{saved['id']}/preview", headers=headers,
                           json=saved['edit_params'])
    assert reopened.status_code == 200
    assert Image.open(io.BytesIO(reopened.content)).size == (236, 247)
    for invalid in [{'crop_left': -0.1}, {'crop_right': 0.6}, {'background': 'orange'}]:
        assert client.post(f"/api/works/{work['id']}/edit", headers=headers,
                           json=invalid).status_code == 422


def test_edit_background_uses_real_alpha_and_keeps_source_private(client, monkeypatch):
    from app.services import imaging
    headers, task_id = finished_task(client)
    work = client.post('/api/works', headers=headers, json={'task_id': task_id}).json()
    stranger = account(client, 'background-stranger')
    source = settings.OUTPUT_DIR / 'red.jpg'
    before = source.read_bytes()
    calls = []

    def matte(path):
        calls.append(path)
        foreground = Image.new('RGBA', (295, 413), (255, 0, 0, 0))
        foreground.paste((255, 0, 0, 255), (80, 80, 215, 333))
        foreground.save(settings.OUTPUT_DIR / 'editor-test-matte.png')
        return '/files/outputs/editor-test-matte.png', False

    monkeypatch.setattr(imaging, 'run_matting', matte)
    route = f"/api/works/{work['id']}/preview"
    assert client.post(route, headers=stranger, json={'background': 'blue'}).status_code == 404
    assert calls == []
    preview = client.post(route, headers=headers, json={'background': 'blue'})
    assert preview.status_code == 200
    with Image.open(io.BytesIO(preview.content)) as image:
        assert all(abs(a - b) < 5 for a, b in zip(image.getpixel((10, 10)),
                                               (67, 142, 219), strict=True))
        assert image.getpixel((140, 180))[0] > 240
    assert not (settings.OUTPUT_DIR / 'editor-test-matte.png').exists()
    edited = client.post(f"/api/works/{work['id']}/edit", headers=headers,
                         json={'background': 'blue', 'crop_top': 0.1})
    assert edited.status_code == 200 and edited.json()['edit_params']['background'] == 'blue'
    assert source.read_bytes() == before
    assert len(calls) == 1  # Preview and save reuse the same immutable source mask.


def test_edit_background_refuses_mock_and_cleans_temporary_output(client, monkeypatch):
    from app.services import imaging
    headers, task_id = finished_task(client)
    work = client.post('/api/works', headers=headers, json={'task_id': task_id}).json()

    def mock_matte(path):
        Image.new('RGB', (295, 413), 'red').save(settings.OUTPUT_DIR / 'editor-mock.png')
        return '/files/outputs/editor-mock.png', True

    monkeypatch.setattr(imaging, 'run_matting', mock_matte)
    response = client.post(f"/api/works/{work['id']}/edit", headers=headers,
                           json={'background': 'white'})
    assert response.status_code == 400
    assert '真实抠图' in response.json()['detail']
    assert not (settings.OUTPUT_DIR / 'editor-mock.png').exists()
    assert len(client.get('/api/works', headers=headers).json()) == 1


def test_sqlite_migration_preserves_existing_data_and_is_repeatable(tmp_path):
    import importlib.util
    assert importlib.util.find_spec('app.core.migrations'), '作品数据库迁移尚未实现'
    from sqlalchemy import create_engine, text

    from app.core.migrations import migrate_works
    engine = create_engine(f'sqlite:///{tmp_path / "old.db"}')
    with engine.begin() as db:
        db.execute(text('CREATE TABLE works (id INTEGER PRIMARY KEY, title TEXT)'))
        db.execute(text("INSERT INTO works VALUES (1, 'old-title')"))
    migrate_works(engine)
    migrate_works(engine)
    with engine.connect() as db:
        assert db.execute(text('SELECT title, category, result_index FROM works')).one() == (
            'old-title', 'general', 0,
        )
    engine.dispose()


def test_dev_timestamp_migration_preserves_legacy_rows(tmp_path):
    from sqlalchemy import create_engine, text

    from app.core.migrations import migrate_works
    engine = create_engine(f'sqlite:///{tmp_path / "legacy-timestamps.db"}')
    with engine.begin() as db:
        for table in ('works', 'orders', 'templates'):
            db.execute(text(f'CREATE TABLE {table} (id INTEGER PRIMARY KEY, title TEXT)'))
            db.execute(text(f"INSERT INTO {table} VALUES (1, 'preserved')"))
    migrate_works(engine)
    migrate_works(engine)
    with engine.connect() as db:
        for table in ('works', 'orders', 'templates'):
            title, stamp = db.execute(text(f'SELECT title, created_at FROM {table}')).one()
            assert title == 'preserved' and stamp
    engine.dispose()
