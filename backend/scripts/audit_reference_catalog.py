"""Audit the curated reference files and live database without changing either."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

from app.core.config import BASE_DIR, settings
from app.core.database import SessionLocal
from app.models import Task, Template


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    entries = json.loads((BASE_DIR / 'template_manifest.json').read_text(encoding='utf-8'))
    files, rows, errors = set(), [], []
    genders = defaultdict(set)
    digests = defaultdict(list)
    with SessionLocal() as db:
        for entry in entries:
            name = entry['file']
            if name in files or Path(name).name != name:
                errors.append('Invalid or repeated filename: ' + name)
            files.add(name)
            file = settings.TEMPLATE_DIR / name
            digest = hashlib.sha256(file.read_bytes()).hexdigest() if file.is_file() else None
            if digest != entry['sha256']:
                errors.append('Missing file or digest mismatch: ' + name)
            with Image.open(file) as image:
                size = list(image.size)
                image.verify()
            templates = db.query(Template).filter_by(image_path='/files/templates/' + name).all()
            if len(templates) > 1 or (not entry.get('retired') and not templates):
                errors.append('Expected exactly one catalog record: ' + name)
            for template in templates:
                if template.category != entry['category'] or template.name != entry['name']:
                    errors.append('Database metadata mismatch: ' + name)
                if entry.get('retired') and template.active:
                    errors.append('Retired reference is publicly active: ' + name)
            row = {**entry, 'size': size, 'bytes': file.stat().st_size,
                   'database_ids': [t.id for t in templates],
                   'active': any(t.active for t in templates),
                   'historical_tasks': sum(db.query(Task).filter_by(template_id=t.id).count()
                                           for t in templates)}
            rows.append(row)
            if not entry.get('retired'):
                digests[digest].append(name)
                genders[entry['category']].add(entry.get('subject_gender', 'unknown'))
        counts = Counter(row['category'] for row in rows if row['active'])
        for category in ('idphoto', 'professional', 'portrait', 'avatar', 'graduation', 'children'):
            if counts[category] < 5:
                errors.append('Fewer than five active references: ' + category)
            if not {'male', 'female'} <= genders[category]:
                errors.append('Missing male/female coverage: ' + category)
    duplicates = [names for names in digests.values() if len(names) > 1]
    if duplicates:
        errors.append('Duplicate images found in active categories')
    unlisted = [{'file': file.name, 'bytes': file.stat().st_size}
                for file in settings.TEMPLATE_DIR.iterdir()
                if file.is_file() and file.suffix.lower() in ('.png', '.webp', '.jpg', '.jpeg')
                and file.name not in files]
    report = {'date': '2026-10-15', 'active_counts': dict(counts),
              'total_active': sum(counts.values()), 'gender_coverage': {k: sorted(v) for k,v in genders.items()},
              'duplicate_active_files': duplicates, 'unlisted_images': unlisted,
              'errors': errors, 'references': rows}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('active_counts', 'total_active', 'errors', 'unlisted_images')}, ensure_ascii=True))
    if errors:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
