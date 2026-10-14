from tests.test_student1 import FACE, account


def test_local_only_upload_requires_ownership_but_does_not_grant_cloud_consent(client):
    headers = account(client, 'local_consent')
    response = client.post('/api/photos/upload', headers=headers,
                           files={'file': ('face.jpg', FACE.read_bytes(), 'image/jpeg')},
                           data={'consent': 'true', 'local_only': 'true'})
    assert response.status_code == 200, response.text
    photo = response.json()
    assert photo['consent'] is False
    assert client.post('/api/tasks', headers=headers,
                       json={'photo_id': photo['id'], 'route': 'cloud'}).status_code == 403
    processed = client.post('/api/ai/beautify', headers=headers,
                            json={'photo_id': photo['id'], 'smooth': 0, 'brightness': 10})
    assert processed.status_code == 200, processed.text


def test_local_only_flag_does_not_bypass_ownership_confirmation(client):
    headers = account(client, 'local_no_consent')
    response = client.post('/api/photos/upload', headers=headers,
                           files={'file': ('face.jpg', FACE.read_bytes(), 'image/jpeg')},
                           data={'consent': 'false', 'local_only': 'true'})
    assert response.status_code == 403
