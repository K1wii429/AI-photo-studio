"""将已核验的成员 C 本地参考图加入模板目录；保留后台上下架决定。"""

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image
from sqlalchemy.orm import Session

from app.core.config import BASE_DIR, settings
from app.core.database import Base, SessionLocal, engine
from app.core.migrations import migrate_schema
from app.models import Template


def seed_catalog(db: Session, root: Path, entries: list[dict]) -> int:
    verified = []
    seen = set()
    for entry in entries:
        name = entry['file']
        if not name or name in ('.', '..') or Path(name).name != name or name in seen:
            raise ValueError('模板文件名无效或重复')
        seen.add(name)
        path = root / name
        if not path.is_file() or path.resolve().parent != root.resolve():
            raise ValueError(f'模板素材不存在：{name}')
        if path.stat().st_size > 10_000_000:
            raise ValueError(f'模板素材过大：{name}')
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != entry['sha256']:
            raise ValueError(f'模板素材校验失败：{name}')
        with Image.open(path) as image:
            if image.format not in ('JPEG', 'PNG', 'WEBP') or image.width * image.height > 24_000_000:
                raise ValueError(f'模板素材格式或尺寸无效：{name}')
            image.verify()
        verified.append(entry)

    created = 0
    for entry in verified:
        web_path = '/files/templates/' + entry['file']
        existing = db.query(Template).filter_by(image_path=web_path).first()
        if existing:
            existing.name = entry['name']
            existing.category = entry['category']
            existing.prompt_hint = entry['prompt_hint']
            # Only an explicitly retired catalog entry overrides availability.
            if entry.get('retired'):
                existing.active = False
            continue
        if entry.get('retired'):
            continue
        db.add(Template(name=entry['name'], category=entry['category'],
                        image_path=web_path, prompt_hint=entry['prompt_hint'], active=True))
        created += 1
    db.commit()
    return created


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, default=BASE_DIR / 'template_manifest.json')
    args = parser.parse_args()
    entries = json.loads(args.manifest.read_text(encoding='utf-8'))
    Base.metadata.create_all(engine)
    migrate_schema(engine)
    with SessionLocal() as db:
        count = seed_catalog(db, settings.TEMPLATE_DIR, entries)
    print(f'已导入 {count} 张模板并同步目录分类；保留后台上下架决定，显式淘汰条目下架。')


if __name__ == '__main__':
    main()
