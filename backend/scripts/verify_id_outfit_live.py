"""Run one real ID-photo outfit integration check with a synthetic template person.

Creates a local QA account and one cloud task. Never prints or saves the token.
Do not automatically resubmit if the task result is unknown.
"""

import datetime as dt
import json
import secrets
import time
from pathlib import Path

import httpx

from app.core.config import settings
from app.services.studio_generation import ID_OUTFITS


ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / 'docs' / 'verification' / 'studentC' / 'id-outfit-live-20261015.json'
BASE = 'http://127.0.0.1:8000'


def checked(response):
    if response.is_error:
        raise RuntimeError(f'HTTP {response.status_code}: {response.text[:400]}')
    return response.json()


def main():
    if not settings.DASHSCOPE_API_KEY:
        raise RuntimeError('未配置百炼密钥')
    username = 'qa_id_outfit_' + secrets.token_hex(4)
    password = secrets.token_urlsafe(20)
    report = {'date': dt.date.today().isoformat(), 'model': settings.QWEN_IMAGE_EDIT_MODEL,
              'source': 'cn-idphoto-studio.webp (AI synthetic person)', 'outfit': 'dark_suit',
              'garment_reference': ID_OUTFITS['dark_suit'][0]}
    with httpx.Client(base_url=BASE, timeout=40) as client:
        checked(client.post('/api/auth/register', json={'username': username, 'password': password}))
        token = checked(client.post('/api/auth/login', data={'username': username, 'password': password}))['access_token']
        client.headers['Authorization'] = 'Bearer ' + token
        source = settings.TEMPLATE_DIR / 'cn-idphoto-studio.webp'
        with source.open('rb') as photo:
            uploaded = checked(client.post('/api/photos/upload',
                files={'file': (source.name, photo, 'image/webp')},
                data={'consent': 'true', 'local_only': 'false'}))
        report['source_photo_id'] = uploaded['id']
        created = checked(client.post('/api/tasks', json={
            'photo_id': uploaded['id'], 'route': 'cloud',
            'params': {'category': 'idphoto', 'outfit': 'dark_suit',
                       'spec': 'one_inch', 'background': 'blue', 'n': 1}}))
        report['task_id'] = created['id']
        report['route'] = created['route']
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f"submitted task {created['id']} via {created['route']}", flush=True)
        deadline = time.monotonic() + 600
        while time.monotonic() < deadline:
            task = checked(client.get(f"/api/tasks/{created['id']}"))
            if task['status'] in ('done', 'failed'):
                report.update(status=task['status'], mock=task['mock'], error=task['error'],
                              results=task['results'])
                REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
                print(f"task {created['id']}: {task['status']}, mock={task['mock']}", flush=True)
                if task['status'] != 'done' or task['mock']:
                    raise RuntimeError(task['error'] or '真实换装没有完成')
                return
            time.sleep(5)
        report['status'] = 'unknown_pending'
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        raise RuntimeError('任务仍在处理；请先查询已保存的 task_id，不要重新提交')


if __name__ == '__main__':
    main()
