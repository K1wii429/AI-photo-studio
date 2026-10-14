"""Explicit paid, isolated real API checks using project fictional reference portraits."""

import argparse
import hashlib
import json
import os
from datetime import datetime
from pathlib import Path

from PIL import Image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-paid', action='store_true', required=True)
    parser.add_argument('--scene', choices=['avatar', 'professional', 'portrait'])
    args = parser.parse_args()
    if not args.run_paid:
        return
    backend = Path(__file__).resolve().parents[1]
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    os.environ['DATABASE_URL'] = f'sqlite:///{(backend / ("qa-cloud-" + stamp + ".db")).as_posix()}'
    from fastapi.testclient import TestClient

    from app.core.config import settings
    from app.core.database import SessionLocal
    from app.main import app
    from app.models import Template
    from app.providers import get_provider
    from app.services.orchestrator import settings_path
    from scripts.seed_member_c_templates import seed_catalog

    if get_provider('cloud').mock_mode:
        raise RuntimeError('Real cloud key is not configured')
    with SessionLocal() as db:
        seed_catalog(db, settings.TEMPLATE_DIR, json.loads(
            (backend / 'template_manifest.json').read_text(encoding='utf-8')))
    output = backend.parent / 'docs/verification/studentC' / ('cloud-scenes-' + stamp)
    output.mkdir(parents=True, exist_ok=True)
    report = {'date': stamp, 'model': settings.QWEN_IMAGE_EDIT_MODEL,
              'source': 'AI-generated fictional adult cn-career.png', 'scenes': []}
    with TestClient(app) as client:
        registered = client.post('/api/auth/register', json={
            'username': 'cloud_scene_qa', 'password': 'isolatedCloudQa20261013'})
        registered.raise_for_status()
        token = client.post('/api/auth/login', data={
            'username': 'cloud_scene_qa', 'password': 'isolatedCloudQa20261013'}).json()['access_token']
        headers = {'Authorization': 'Bearer ' + token}
        source = settings.TEMPLATE_DIR / 'cn-career.png'
        uploaded = client.post('/api/photos/upload', headers=headers, data={'consent': 'true'},
                               files={'file': ('fictional.png', source.read_bytes(), 'image/png')})
        uploaded.raise_for_status()
        photo_id = uploaded.json()['id']
        scenes = [
            ('avatar', 'cn-avatar.png', 1, '保持原人物五官比例，正面单人清透蓝底头像'),
            ('professional', 'cn-career.png', 4, '保持原人物身份，灰调商务西装职业照；四种自然构图与光线'),
            ('portrait', 'cn-newchinese.png', 1,
             '仅自然提亮眼周并保留眼形与原五官比例；整理低马尾发型；现代新中式立领服装；'
             '轻微侧身肖像；自然微笑；中国园林背景。不要改变人物身份与年龄'),
        ]
        for category, name, count, instruction in scenes:
            if args.scene and category != args.scene:
                continue
            with SessionLocal() as db:
                template = db.query(Template).filter(Template.image_path == '/files/templates/' + name).one()
                template_id = template.id
            print(f'Real cloud task: {category}, n={count}', flush=True)
            created = client.post('/api/tasks', headers=headers, json={
                'photo_id': photo_id, 'route': 'cloud', 'template_id': template_id,
                'params': {'category': category, 'n': count, 'instruction': instruction}})
            if created.status_code != 200:
                report['request_error'] = created.json().get('detail', 'Task request failed')
                (output / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
                print('Stopped before task: ' + str(report['request_error']), flush=True)
                return
            task = client.get('/api/tasks/' + str(created.json()['id']), headers=headers).json()
            record = {'category': category, 'template': name, 'task_id': task['id'],
                      'status': task['status'], 'mock': task['mock'], 'error': task.get('error'),
                      'results': [], 'cloud_job': task.get('params', {}).get('_cloud_job')}
            report['scenes'].append(record)
            (output / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
            if task['status'] != 'done' or task['mock'] or len(task['results']) != count:
                print(f"Stopped: {task['status']}; {task.get('error')}", flush=True)
                return
            for index, web_path in enumerate(task['results']):
                path = Path(settings_path(web_path))
                destination = output / f'{category}-{index + 1}.png'
                destination.write_bytes(path.read_bytes())
                with Image.open(path) as image:
                    record['results'].append({'index': index, 'size': image.size,
                                              'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
                    if category == 'avatar':
                        assert image.size == (512, 512)
            assert len({item['sha256'] for item in record['results']}) == count
            selected = count - 1
            saved = client.post('/api/works', headers=headers, json={
                'task_id': task['id'], 'result_index': selected, 'title': '真实云端场景验收'})
            saved.raise_for_status()
            downloaded = client.get('/api/works/' + str(saved.json()['id']) + '/download', headers=headers)
            downloaded.raise_for_status()
            assert hashlib.sha256(downloaded.content).hexdigest() == record['results'][selected]['sha256']
            record['saved_result_index'] = selected
            record['download_matches_selected'] = True
            (output / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
            print(f'Passed runtime: {category}; visual review still required', flush=True)
    print(f'Results: {output}', flush=True)


if __name__ == '__main__':
    main()
