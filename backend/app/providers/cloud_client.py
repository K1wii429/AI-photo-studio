"""百炼 HTTP 调用、并发安全的每日预算和受限结果下载。"""

import logging
import re
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

import httpx

from ..core.config import settings

MAX_DOWNLOAD = 20 * 1024 * 1024


class ModelUnavailableError(ValueError):
    """The requested model is unavailable while the credential remains valid."""


class CloudResultUnknownError(ValueError):
    """A submitted request failed locally; cloud completion cannot be inferred."""


class CloudClient:
    def __init__(self, api_key):
        self.api_key = api_key

    def _reserve(self, amount):
        day = datetime.now(timezone(timedelta(hours=8))).date().isoformat()
        settings.CLOUD_QUOTA_DB.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(settings.CLOUD_QUOTA_DB, timeout=10)) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS usage (day TEXT PRIMARY KEY, amount INTEGER)')
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT amount FROM usage WHERE day=?', (day,)).fetchone()
            current = row[0] if row else 0
            if current + amount > settings.CLOUD_DAILY_LIMIT:
                raise ValueError('今日云端调用已达到上限，请明日再试或选择本地路线')
            db.execute('INSERT INTO usage VALUES (?, ?) ON CONFLICT(day) DO UPDATE SET amount=?',
                       (day, current + amount, current + amount))

    def _send(self, model, messages, **parameters):
        response = httpx.post(
            settings.DASHSCOPE_BASE_URL.rstrip('/')
            + '/services/aigc/multimodal-generation/generation',
            headers={'Authorization': f'Bearer {self.api_key}', 'Content-Type': 'application/json'},
            json={'model': model, 'input': {'messages': messages}, 'parameters': parameters},
            timeout=settings.CLOUD_TIMEOUT,
        )
        if response.status_code != 200:
            try:
                error = response.json()
            except ValueError:
                error = {}
            model_missing = (isinstance(error, dict)
                             and error.get('code') == 'InvalidParameter'
                             and str(error.get('message', '')).strip() == 'Model not exist.')
            return {'status_code': response.status_code, 'model_missing': model_missing}
        return {**response.json(), 'status_code': 200}

    def call(self, model, messages, **parameters):
        amount = parameters.get('n', 1)
        for attempt in range(settings.CLOUD_MAX_RETRIES + 1):
            self._reserve(amount)
            try:
                response = self._send(model, messages, **parameters)
            except Exception as exc:
                logging.getLogger(__name__).warning(
                    'Cloud request result unknown: model=%s error_type=%s',
                    model, type(exc).__name__,
                )
                raise CloudResultUnknownError(
                    '云端连接异常，任务结果未知；请先检查云端记录，确认后再重试'
                ) from None
            status = response.get('status_code', 200)
            if status == 200:
                return response
            if status in (429, 503) and attempt < settings.CLOUD_MAX_RETRIES:
                time.sleep(min(2 ** attempt, 4))
                continue
            if status in (401, 403):
                raise ValueError('云端认证或权限失败，请检查地域与密钥配置')
            if response.get('model_missing'):
                raise ModelUnavailableError('所选模型当前不可调用，请核对地域、模型版本与业务空间')
            if status == 429:
                raise ValueError('云端请求受限，请稍后再试')
            raise ValueError('云端请求被拒绝，请检查模型、参数及内容审核要求')
        raise ValueError('云端请求未完成')

    def download(self, url):
        parsed = urlparse(url)
        host = parsed.hostname or ''
        oss_host = re.fullmatch(
            r'dashscope-(?:[a-z0-9]+|result(?:-[a-z0-9-]+)?)'
            r'\.oss-(?:accelerate|cn-[a-z0-9]+(?:-[a-z0-9]+)*)\.aliyuncs\.com', host,
        )
        if not (parsed.scheme == 'https' and oss_host
                and parsed.port in (None, 443)
                and not parsed.username and not parsed.password):
            raise ValueError('云端返回了不受信任的图片下载地址')
        chunks, total = [], 0
        try:
            with httpx.stream('GET', url, timeout=30, follow_redirects=False) as response:
                response.raise_for_status()
                for chunk in response.iter_bytes():
                    total += len(chunk)
                    if total > MAX_DOWNLOAD:
                        raise ValueError('云端图片超过下载大小上限')
                    chunks.append(chunk)
        except httpx.HTTPError:
            raise ValueError('云端图片下载失败，请稍后重试') from None
        return b''.join(chunks)
