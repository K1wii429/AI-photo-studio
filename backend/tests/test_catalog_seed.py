import hashlib

import pytest
from PIL import Image

from app.core.database import SessionLocal
from app.models import Template


def test_catalog_seed_checks_asset_and_preserves_admin_state(tmp_path):
    from scripts.seed_member_c_templates import seed_catalog

    asset = tmp_path / 'graduation-example.jpg'
    Image.new('RGB', (48, 64), 'blue').save(asset)
    entry = {
        'file': asset.name,
        'sha256': hashlib.sha256(asset.read_bytes()).hexdigest(),
        'name': '毕业照示例',
        'category': 'graduation',
        'prompt_hint': '保留身份特征，参考学士服风格',
    }
    with SessionLocal() as db:
        assert seed_catalog(db, tmp_path, [entry]) == 1
        assert seed_catalog(db, tmp_path, [entry]) == 0
        template = db.query(Template).filter_by(image_path='/files/templates/' + asset.name).one()
        template.active = False
        db.commit()
        assert seed_catalog(db, tmp_path, [entry]) == 0
        assert db.get(Template, template.id).active is False
        revised = {**entry, 'category': 'idphoto', 'name': '重新归类的证件照'}
        assert seed_catalog(db, tmp_path, [revised]) == 0
        assert db.get(Template, template.id).category == 'idphoto'
        assert db.get(Template, template.id).active is False
        template.active = True
        db.commit()
        assert seed_catalog(db, tmp_path, [{**revised, 'retired': True}]) == 0
        assert db.get(Template, template.id).active is False
        with pytest.raises(ValueError, match='校验'):
            seed_catalog(db, tmp_path, [{**entry, 'sha256': '0' * 64}])
        assert db.query(Template).count() == 1
