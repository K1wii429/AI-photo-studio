"""Member 1 regression checks against the current studio, isolated by conftest."""

import io

import pytest
from PIL import Image, ImageDraw
from sqlalchemy import create_engine, text
from test_student1 import FACE, account, upload

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.migrations import migrate_works
from app.models import Photo, Task, Template
from app.services.photo_tools import inspect_image, local_photo_path


def test_profile_contacts_avatar_preferences_persist_and_authenticate(client):
    headers = account(client, 'member-one')
    profile = {'display_name': ' Me1on ', 'email': ' one@example.com ', 'phone': '+86 138-00000000',
               'creation_preferences': {'route': 'local', 'category': 'avatar', 'spec': 'avatar'}}
    response = client.put('/api/users/me', headers=headers, json=profile)
    assert response.status_code == 200, response.text
    assert response.json()['display_name'] == 'Me1on'
    assert response.json()['phone'] == '+8613800000000'
    assert client.post('/api/auth/login', data={
        'username': '+86 138-00000000', 'password': 'secret123'}).status_code == 200
    assert response.json()['creation_preferences'] == profile['creation_preferences']
    # Updating a single contact must preserve the user's nickname and defaults.
    updated = client.put('/api/users/me', headers=headers, json={'phone': '13900000000'}).json()
    assert updated['display_name'] == 'Me1on' and updated['email'] == 'one@example.com'
    assert updated['creation_preferences'] == profile['creation_preferences']
    for identity in ('member-one', 'ONE@example.com', '13900000000'):
        assert client.post('/api/auth/login', data={
            'username': identity, 'password': 'secret123'}).status_code == 200
    avatar = client.post('/api/users/me/avatar', headers=headers,
                         files={'file': ('face.jpg', FACE.read_bytes(), 'image/jpeg')})
    assert avatar.status_code == 200, avatar.text
    path = avatar.json()['avatar_path']
    response = client.get(path, headers=headers)
    assert response.status_code == 200
    with Image.open(io.BytesIO(response.content)) as image:
        assert image.size == (512, 512)
    assert client.get('/api/users/me', headers=headers).json()['avatar_path'] == path
    assert client.get(path).status_code == 401
    others = account(client, 'other-member')
    assert client.get(path, headers=others).status_code == 404
    assert client.put('/api/users/me', headers=others,
                      json={'email': 'ONE@example.com'}).status_code == 409
    assert client.put('/api/users/me', headers=others,
                      json={'phone': '13900000000'}).status_code == 409
    assert client.put('/api/users/me', headers=others,
                      json={'creation_preferences': {'route': 'unknown'}}).status_code == 422
    assert client.post('/api/users/me/avatar', headers=headers,
                       files={'file': ('fake.jpg', b'not an image', 'image/jpeg')}).status_code == 400


def test_username_normalization_prevents_unusable_or_ambiguous_accounts(client):
    assert client.post('/api/auth/register', json={
        'username': '   ', 'password': 'secret123'}).status_code == 422
    assert client.post('/api/auth/register', json={
        'username': 'member one', 'password': 'secret123'}).status_code == 422
    response = client.post('/api/auth/register', json={
        'username': ' member-one ', 'password': 'secret123'})
    assert response.status_code == 200 and response.json()['username'] == 'member-one'
    assert client.post('/api/auth/login', data={
        'username': ' member-one ', 'password': 'secret123'}).status_code == 200


def test_camera_guidance_has_real_eye_positions_and_does_not_save_frames(client):
    headers = account(client, 'camera-member')
    before_uploads = set(settings.UPLOAD_DIR.iterdir())
    before_outputs = set(settings.OUTPUT_DIR.iterdir())
    payload = {'file': ('frame.jpg', FACE.read_bytes(), 'image/jpeg')}
    assert client.post('/api/photos/guidance', files=payload).status_code == 401
    for _ in range(2):
        response = client.post('/api/photos/guidance', headers=headers, files=payload)
        assert response.status_code == 200, response.text
        quality = response.json()
        assert quality['passed'] and quality['face_count'] == 1 and not quality['mock']
        assert {'left_eye', 'right_eye', 'nose', 'chin'} <= {
            point['name'] for point in quality['landmarks']}
        assert len(quality['landmarks']) == quality['metrics']['landmark_count'] == 478
        assert set(quality['landmarks'][0]) == {'index', 'name', 'x', 'y', 'z'}
        assert quality['capabilities']['eye_centers'] is True
        assert quality['capabilities']['precise_landmarks'] is True
        assert quality['capabilities']['eye_open_state'] is True
        assert quality['capabilities']['head_pose'] is True
        assert quality['metrics']['left_eye_aspect_ratio'] > 0.17
        assert abs(quality['metrics']['yaw_degrees']) < 20
        assert quality['method'] == 'mediapipe+opencv'
        assert quality['capabilities']['full_occlusion'] is False
        assert quality['warnings']
    assert set(settings.UPLOAD_DIR.iterdir()) == before_uploads
    assert set(settings.OUTPUT_DIR.iterdir()) == before_outputs
    with SessionLocal() as db:
        assert db.query(Photo).count() == 0 and db.query(Task).count() == 0


def test_real_occluded_face_and_large_rotation_are_rejected():
    with Image.open(FACE) as source:
        occluded = source.copy()
        ImageDraw.Draw(occluded).rectangle((180, 85, 270, 120), fill=(0, 0, 0))
        assert not inspect_image(occluded)['passed']
        assert not inspect_image(source.rotate(30, Image.Resampling.BICUBIC))['passed']


def test_real_landmarker_rejects_drawn_closed_lids_and_hidden_lower_face():
    """Exercise the actual CPU model on controlled alterations of the public fixture."""
    with Image.open(FACE) as source:
        closed = source.copy()
        draw = ImageDraw.Draw(closed)
        for box in [(190, 94, 215, 106), (234, 97, 257, 109)]:
            draw.rectangle(box, fill=(192, 153, 126))
            draw.line((box[0], box[1] + 6, box[2], box[1] + 6), fill=(45, 30, 25), width=2)
        quality = inspect_image(closed)
        assert not quality['passed']
        assert min(quality['metrics']['left_eye_aspect_ratio'],
                   quality['metrics']['right_eye_aspect_ratio']) < 0.17
        assert any('闭眼' in issue for issue in quality['issues'])
        blocked = source.copy()
        ImageDraw.Draw(blocked).rectangle((185, 119, 264, 165), fill='white')
        quality = inspect_image(blocked)
        assert not quality['passed']
        assert any('明显遮挡' in issue for issue in quality['issues'])
        cropped = source.crop((160, 90, 290, 215)).resize((512, 512))
        quality = inspect_image(cropped)
        assert not quality['passed']
        assert any('不完整' in issue for issue in quality['issues'])


@pytest.mark.parametrize('content', [None, b'corrupt-model'])
def test_missing_or_corrupt_landmark_model_blocks_quality_and_task(client, monkeypatch,
                                                                  tmp_path, content):
    model = tmp_path / 'missing.task'
    if content:
        model.write_bytes(content)
    monkeypatch.setattr(settings, 'FACE_QUALITY_MODEL', model)
    headers = account(client, 'unready-model-member')
    photo = upload(client, headers).json()
    response = client.post('/api/ai/check', headers=headers, json={'photo_id': photo['id']})
    assert response.status_code == 200
    quality = response.json()
    assert not quality['passed'] and quality['method'] == 'opencv+unavailable'
    assert not quality['capabilities']['precise_landmarks']
    assert any('prepare_face_quality' in issue for issue in quality['issues'])
    assert client.post('/api/tasks', headers=headers, json={
        'photo_id': photo['id'], 'route': 'local'}).status_code == 400


def test_eyelid_geometry_distinguishes_closed_eyes():
    import numpy as np

    from app.services.face_landmarks import eye_aspect_ratio

    open_eye = np.array([(0, 0), (2, 2), (6, 2), (8, 0), (6, -2), (2, -2)])
    closed_eye = open_eye.copy()
    closed_eye[:, 1] = 0
    assert eye_aspect_ratio(open_eye, list(range(6))) > 0.17
    assert eye_aspect_ratio(closed_eye, list(range(6))) < 0.17


def test_task_rejects_wrong_type_spec_and_propagates_major_parameters(client, monkeypatch):
    headers = account(client, 'parameters-member')
    photo = upload(client, headers).json()
    with SessionLocal() as db:
        template = Template(name='Avatar reference', category='avatar')
        db.add(template)
        db.commit()
        template_id = template.id
    monkeypatch.setattr('app.api.ai.run_task', lambda task_id: None)
    response = client.post('/api/tasks', headers=headers, json={
        'photo_id': photo['id'], 'template_id': template_id, 'route': 'local',
        'params': {'category': 'portrait'}})
    assert response.status_code == 400
    response = client.post('/api/tasks', headers=headers, json={
        'photo_id': photo['id'], 'params': {'category': 'idphoto', 'spec': 'avatar'}})
    assert response.status_code == 400
    params = {'category': 'avatar', 'spec': 'avatar', 'strength': 0.35,
              'n': 3, 'instruction': '自然光'}
    response = client.post('/api/tasks', headers=headers, json={
        'photo_id': photo['id'], 'template_id': template_id, 'route': 'local', 'params': params})
    assert response.status_code == 200, response.text
    task = client.get(f"/api/tasks/{response.json()['id']}", headers=headers).json()
    assert task['route'] == 'local' and task['template_id'] == template_id
    assert all(task['params'][key] == value for key, value in params.items())


def test_crop_handles_owned_processed_photo_and_rolls_back_failed_storage(client, monkeypatch):
    headers = account(client, 'crop-member')
    photo = upload(client, headers).json()
    processed = client.post('/api/ai/beautify', headers=headers,
                            json={'photo_id': photo['id'], 'smooth': 0}).json()
    response = client.post('/api/photos/crop', headers=headers,
                           json={'photo_id': processed['processed_id'], 'spec': 'small_two_inch'})
    assert response.status_code == 200, response.text
    assert (response.json()['width'], response.json()['height']) == (390, 567)
    before = set(settings.UPLOAD_DIR.iterdir())
    # Source inspection succeeds; derived inspection failure must remove its file.
    original = __import__('app.api.photos', fromlist=['check_image']).check_image
    calls = 0
    def fail_derived(path):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError('injected detector failure')
        return original(path)
    monkeypatch.setattr('app.api.photos.check_image', fail_derived)
    with pytest.raises(RuntimeError, match='injected'):
        client.post('/api/photos/crop', headers=headers,
                    json={'photo_id': photo['id'], 'spec': 'portrait'})
    assert set(settings.UPLOAD_DIR.iterdir()) == before


def test_private_photo_check_rejects_symlink_outside_storage(tmp_path, monkeypatch):
    root = tmp_path / 'uploads'
    root.mkdir()
    outside = tmp_path / 'private.jpg'
    outside.write_bytes(FACE.read_bytes())
    (root / 'linked.jpg').symlink_to(outside)
    monkeypatch.setattr(settings, 'UPLOAD_DIR', root)
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as error:
        local_photo_path('/files/uploads/linked.jpg')
    assert error.value.status_code == 404


def test_profile_migration_preserves_existing_user_and_is_repeatable(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    with engine.begin() as connection:
        connection.execute(text('CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT)'))
        connection.execute(text("INSERT INTO users VALUES (1, 'existing-member')"))
    migrate_works(engine)
    migrate_works(engine)
    with engine.connect() as connection:
        row = connection.execute(text(
            'SELECT username, phone, avatar_path, creation_preferences FROM users')).one()
        assert tuple(row) == ('existing-member', '', '', '{}')
    engine.dispose()
