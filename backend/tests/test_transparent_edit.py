"""A locally matted work remains transparent through preview, edits and download."""

import io

from PIL import Image

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import Photo
from tests.test_student1 import account


def test_transparent_work_survives_crop_and_brightness_edit(client):
    headers = account(client, 'alpha_editor')
    alpha = Image.new('L', (128, 160), 0)
    alpha.paste(180, (30, 20, 100, 145))
    image = Image.new('RGBA', alpha.size, (100, 80, 60, 255))
    image.putalpha(alpha)
    image.save(settings.OUTPUT_DIR / 'alpha_test.png')
    with SessionLocal() as db:
        from app.models import User
        user = db.query(User).filter(User.username == 'alpha_editor').one()
        photo = Photo(user_id=user.id, filename='alpha.png', path='/files/outputs/alpha_test.png',
                      consent=False, status='matting', width=128, height=160)
        db.add(photo)
        db.commit()
        processed_id = photo.id
    saved = client.post('/api/works/local', headers=headers,
                        json={'processed_id': processed_id}).json()
    params = {'brightness': 1.1, 'crop_left': .1}
    preview = client.post(f"/api/works/{saved['id']}/preview", headers=headers, json=params)
    assert preview.status_code == 200
    assert preview.headers['content-type'] == 'image/png'
    with Image.open(io.BytesIO(preview.content)) as output:
        assert output.getchannel('A').tobytes() == alpha.crop((13, 0, 128, 160)).tobytes()
    edited = client.post(f"/api/works/{saved['id']}/edit", headers=headers, json=params)
    assert edited.status_code == 200
    downloaded = client.get(f"/api/works/{edited.json()['id']}/download", headers=headers)
    with Image.open(io.BytesIO(downloaded.content)) as output:
        assert output.format == 'PNG'
        assert output.getchannel('A').tobytes() == alpha.crop((13, 0, 128, 160)).tobytes()
        assert output.getpixel((40, 40))[:3] != image.getpixel((53, 40))[:3]
