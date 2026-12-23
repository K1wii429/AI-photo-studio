"""成员 C（F37）：Qwen 编辑、文生图及 VL 质检的本地文件适配。"""

import base64
import io
import json
import shutil
import uuid
from pathlib import Path

from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from ..core.config import settings
from .base import ImageEditProvider
from .cloud_client import CloudClient, CloudImageError, CloudTaskPendingError, ModelUnavailableError


def _mock_copy(src: str, tag: str = 'mock') -> str:
    dest = settings.OUTPUT_DIR / f'{tag}_{uuid.uuid4().hex}{Path(src).suffix or ".jpg"}'
    shutil.copy(src, dest)
    return str(dest)


class CloudQuality(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    passed: StrictBool
    face_count: int = Field(ge=0, le=100)
    issues: list[str]


def image_data(path):
    file = Path(path)
    if not file.is_file() or file.stat().st_size > 10 * 1024 * 1024:
        raise ValueError('云端输入图片不存在或超过 10MB')
    # Windows may not register WebP in its MIME database. Use the verified
    # extension so a valid reference does not fail before reaching the model.
    mime = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
            '.webp': 'image/webp'}.get(file.suffix.lower())
    if mime not in ('image/png', 'image/jpeg', 'image/webp'):
        raise ValueError('云端输入图片格式不受支持')
    with Image.open(file) as image:
        if image.width * image.height > 24_000_000:
            raise ValueError('云端输入图片像素过大')
        image.verify()
    return f'data:{mime};base64,{base64.b64encode(file.read_bytes()).decode()}'


def count(params):
    n = (params or {}).get('n', 1)
    if type(n) is not int or not 1 <= n <= 4:
        raise ValueError('方案数量必须为 1–4')
    return n


class DashScopeProvider(ImageEditProvider):
    name = 'cloud'

    def __init__(self):
        self.provider = settings.CLOUD_PROVIDER
        tokendance = self.provider == 'tokendance'
        if tokendance:
            self.api_key = settings.TOKENDANCE_API_KEY.strip()
            self.edit_model = self.t2i_model = settings.TOKENDANCE_IMAGE_MODEL
            self.edit_fallback_model = ''
            self.vl_model = None  # 该网关的 VL 模型不走百炼多模态协议
        else:
            self.api_key = settings.DASHSCOPE_API_KEY
            self.edit_model = settings.QWEN_IMAGE_EDIT_MODEL
            self.edit_fallback_model = settings.QWEN_IMAGE_FALLBACK_MODEL
            self.t2i_model = settings.QWEN_TEXT_TO_IMAGE_MODEL
            self.vl_model = settings.QWEN_VL_CHECK_MODEL
        self.last_edit_model = self.edit_model
        self.client = CloudClient(self.api_key, tokendance=tokendance)

    @property
    def mock_mode(self):
        return not self.api_key or self.api_key.startswith('sk-xxx')

    def _images(self, response, expected):
        paths = []
        try:
            urls = [item['image'] for choice in response['output']['choices']
                    for item in choice['message']['content'] if 'image' in item]
            if len(urls) != expected or len(set(urls)) != expected:
                raise ValueError('云端未返回对应数量的独立图片')
            for url in urls:
                data = self.client.download(url)
                with Image.open(io.BytesIO(data)) as image:
                    if image.width * image.height > 24_000_000:
                        raise ValueError('云端图片像素过大')
                    image.load()
                    dest = settings.OUTPUT_DIR / f'cloud_{uuid.uuid4().hex}.png'
                    image.save(dest, 'PNG', dpi=(300, 300))
                    paths.append(str(dest))
            return paths
        except Exception:
            for path in paths:
                Path(path).unlink(missing_ok=True)
            raise CloudImageError('云端已响应，但图片未能保存。请先核对调用记录，重新生成可能再次计费。') from None

    def edit_image(self, image_path, instruction, params=None):
        params = params or {}
        n = count(params)
        if self.mock_mode:
            if self.client.resume_job:
                raise CloudTaskPendingError('请恢复原云端配置后重新查询任务')
            results = []
            for _ in range(n):
                dest = settings.OUTPUT_DIR / f'cloud_mock_{uuid.uuid4().hex}{Path(image_path).suffix}'
                shutil.copy(image_path, dest)
                results.append(str(dest))
            return results
        if params.get('consent') is not True:
            raise ValueError('原图上云必须取得授权')
        content = [{'image': image_data(image_path)}]
        if params.get('template_image'):
            ref = Path(params['template_image']).resolve()
            if not ref.is_relative_to(settings.TEMPLATE_DIR.resolve()):
                raise ValueError('参考图必须来自配置的模板目录')
            content.append({'image': image_data(ref)})
            instruction = ('图1是唯一人物身份来源，严格保留其五官、年龄、脸型、肤色与原有性别；'
                           '图2仅参考服装、场景环境、光线氛围与半身构图，不得采用图2人物的身份、面部或性别特征；'
                           '请彻底替换图1原有的背景和旧服装，将图1人物自然融入图2的场景氛围与穿搭中；'
                           + instruction)
        content.append({'text': instruction})
        messages = [{'role': 'user', 'content': content}]
        self.last_edit_model = self.edit_model
        try:
            response = self.client.call(self.edit_model, messages,
                                        n=n, watermark=False, prompt_extend=False)
        except ModelUnavailableError:
            if not self.edit_fallback_model or self.edit_fallback_model == self.edit_model:
                raise
            self.last_edit_model = self.edit_fallback_model
            response = self.client.call(self.edit_fallback_model, messages,
                                        n=n, watermark=False, prompt_extend=False)
        return self._images(response, n)

    def text_to_image(self, prompt, params=None):
        n = count(params)
        if self.mock_mode:
            from ..services.studio_images import save_output
            return [save_output(Image.new('RGB', (512, 512), (220, 225, 230)), 't2i_mock')
                    for _ in range(n)]
        response = self.client.call(self.t2i_model,
                                    [{'role': 'user', 'content': [{'text': prompt}]}],
                                    n=n, size='1024*1024', watermark=False, prompt_extend=False)
        return self._images(response, n)

    def check_quality(self, image_path, *, consent=False):
        if self.mock_mode:
            return {'passed': True, 'face_count': 1, 'issues': [], 'mock': True}
        if not consent:
            raise ValueError('云端质检必须取得原图上云授权')
        if not self.vl_model:
            raise ValueError('TokenDance 图像接口不支持云端质检，请使用工作台的本地质检')
        messages = [{'role': 'user', 'content': [
            {'image': image_data(image_path)},
            {'text': '检查是否单人正脸、清晰、无遮挡。只返回JSON：'
                     '{"passed":boolean,"face_count":integer,"issues":[不合格原因]}。'
                     '有任何不合格项则passed为false。'},
        ]}]
        response = self.client.call(self.vl_model, messages)
        try:
            text = ''.join(item.get('text', '') for choice in response['output']['choices']
                           for item in choice['message']['content']).strip()
            if text.startswith('```'):
                text = text.split('\n', 1)[1].rsplit('```', 1)[0].strip()
            quality = CloudQuality.model_validate(json.loads(text))
            if quality.passed and (quality.face_count != 1 or quality.issues):
                raise ValueError('质检结果矛盾')
            return {**quality.model_dump(), 'mock': False}
        except Exception:
            raise ValueError('云端质检返回格式无效') from None
