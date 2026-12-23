from PIL import Image

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import Template


def test_public_webp_reference_has_browser_image_content_type(client, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, 'TEMPLATE_DIR', tmp_path)
    Image.new('RGB', (60, 80), 'blue').save(tmp_path / 'reference.webp', 'WEBP')
    with SessionLocal() as db:
        db.add(Template(name='蓝底参考', category='idphoto', image_path='/files/templates/reference.webp', active=True))
        db.commit()
    response = client.get('/files/templates/reference.webp')
    assert response.status_code == 200
    assert response.headers['content-type'] == 'image/webp'
