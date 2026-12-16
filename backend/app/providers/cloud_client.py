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
TOKENDANCE_BASE_URL = 'https://tokendance.space/gateway/alibaba/api/v1'


class ModelUnavailableError(ValueError):
    """The requested model is unavailable while the credential remains valid."""


class CloudResultUnknownError(ValueError):
    """A submitted request failed locally; cloud completion cannot be inferred."""


class CloudTaskPendingError(ValueError):
    """A recorded cloud task can be queried again without submitting generation."""


class CloudImageError(ValueError):
    """Image generation was accepted but no usable local result was saved."""


class CloudClient:
    def __init__(self, api_key, *, tokendance=False):
        self.api_key = api_key
        # 固定词元跳动网关，避免百炼地域配置把另一套凭据发往错误地址。
        self.base_url = TOKENDANCE_BASE_URL if tokendance else settings.DASHSCOPE_BASE_URL.rstrip('/')
        self.resume_job = None
        self.on_accepted = None

    @staticmethod
    def uses_async(model):
        return model.startswith('qwen-image-3.0')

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
        asynchronous = self.uses_async(model)
        headers = {'Authorization': f'Bearer {self.api_key}', 'Content-Type': 'application/json'}
        if asynchronous:
            headers['X-DashScope-Async'] = 'enable'
        response = httpx.post(
            self.base_url
            + ('/services/aigc/image-generation/generation' if asynchronous
               else '/services/aigc/multimodal-generation/generation'),
            headers=headers,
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
        if self.resume_job:
            if (self.resume_job.get('model') != model
                    or self.resume_job.get('base_url') != self.base_url
                    or not self.uses_async(model)):
                raise CloudTaskPendingError('云端任务地域或模型配置已改变，请恢复原配置后重新查询')
            return self._poll(self.resume_job)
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
                if self.uses_async(model):
                    job_id = response.get('output', {}).get('task_id', '')
                    if not isinstance(job_id, str) or not re.fullmatch(r'[a-zA-Z0-9-]{1,128}', job_id):
                        raise CloudResultUnknownError('云端未返回有效任务编号，结果未知；请先核查云端记录')
                    job = {'task_id': job_id, 'model': model,
                           'base_url': self.base_url, 'state': 'PENDING'}
                    self.resume_job = job
                    if self.on_accepted:
                        self.on_accepted(dict(job))
                    return self._poll(job)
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

    def _poll(self, job):
        job_id = job.get('task_id', '')
        if not isinstance(job_id, str) or not re.fullmatch(r'[a-zA-Z0-9-]{1,128}', job_id):
            raise CloudTaskPendingError('云端任务编号无效，请联系维护人员核查记录')
        deadline = time.monotonic() + settings.CLOUD_TASK_TIMEOUT
        while time.monotonic() < deadline:
            try:
                response = httpx.get(
                    self.base_url + '/tasks/' + job_id,
                    headers={'Authorization': f'Bearer {self.api_key}'},
                    timeout=min(settings.CLOUD_TIMEOUT, max(1, deadline - time.monotonic())),
                )
                if response.status_code != 200:
                    raise CloudTaskPendingError('云端任务查询暂不可用；请重新查询原任务，勿重复提交')
                result = response.json()
            except (httpx.HTTPError, ValueError) as exc:
                if isinstance(exc, CloudTaskPendingError):
                    raise
                logging.getLogger(__name__).warning('Cloud task query interrupted: error_type=%s',
                                                     type(exc).__name__)
                raise CloudTaskPendingError(
                    '云端任务已提交，结果尚未确认；请重新查询原任务，勿重复提交'
                ) from None
            state = result.get('output', {}).get('task_status')
            if state == 'SUCCEEDED':
                if self.on_accepted:
                    self.on_accepted({**job, 'state': state})
                return {**result, 'status_code': 200}
            if state in ('FAILED', 'CANCELED'):
                if self.on_accepted:
                    self.on_accepted({**job, 'state': state})
                raise ValueError('云端任务未生成成功，请核查内容和模型参数后重试')
            if state not in ('PENDING', 'RUNNING'):
                raise CloudTaskPendingError('云端任务状态未知或已过期，请核查记录；不会重新提交')
            time.sleep(min(2, max(0, deadline - time.monotonic())))
        raise CloudTaskPendingError('云端仍在处理或查询等待超时；请重新查询原任务，勿重复提交')

    def download(self, url):
        parsed = urlparse(url)
        host = parsed.hostname or ''
        oss_host = re.fullmatch(
            r'dashscope-(?:[a-z0-9]+|result(?:-[a-z0-9-]+)?)'
            r'\.oss-(?:accelerate|cn-[a-z0-9]+(?:-[a-z0-9]+)*)\.aliyuncs\.com', host,
        )
        gateway_resource = (
            self.base_url == TOKENDANCE_BASE_URL and host == 'tokendance.space'
            and re.fullmatch(r'/gateway/resources/[A-Za-z0-9_-][A-Za-z0-9_.-]*', parsed.path)
        )
        if not (parsed.scheme == 'https' and (oss_host or gateway_resource)
                and parsed.port in (None, 443)
                and parsed.username is None and parsed.password is None):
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
