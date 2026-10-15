import json
from collections import defaultdict
from pathlib import Path


def test_curated_catalog_has_unique_images_and_balanced_subjects_in_every_category():
    entries = json.loads((Path(__file__).parents[1] / 'template_manifest.json').read_text(encoding='utf-8'))
    active = [entry for entry in entries if not entry.get('retired')]
    assert len({entry['file'] for entry in entries}) == len(entries)
    assert len({entry['sha256'] for entry in active}) == len(active)
    categories = defaultdict(list)
    for entry in active:
        categories[entry['category']].append(entry)
    assert set(categories) == {'professional', 'portrait', 'avatar', 'graduation', 'idphoto', 'children'}
    for references in categories.values():
        assert len(references) >= 5
        assert {'male', 'female'} <= {entry.get('subject_gender') for entry in references}
    assert next(e for e in active if e['file'] == 'cn-avatar.png')['category'] == 'idphoto'
