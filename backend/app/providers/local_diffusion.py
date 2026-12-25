"""本地引擎：轻量扩散模型（成员B 负责，F38）。

实现指引见 docs/AI照相馆-技术方案.md 第十三节：
  - diffusers + SD-Turbo（现成权重，CPU 可跑，1-4 步出图）
  - 文生图（模板/素材生成）、图生图（本地路线的指令编辑与风格迁移 F21）
  - F09 抠图的 rembg 实现见 services/imaging.py

依赖策略：torch/diffusers 属重依赖，放在 requirements-ml.txt（CI 不安装，保证 CI 轻量）。
未安装时 mock_mode=True，任务以 mock 结果完成并在 Task.mock 上打标记。
"""

from __future__ import annotations

import json
import math
import re
import threading
import uuid
from pathlib import Path
from typing import Any

from PIL import Image

from ..core.config import BASE_DIR, settings
from .base import ImageEditProvider
from .dashscope import _mock_copy

# 管线缓存：模型很重，同一进程内只加载一次
_PIPELINES: dict[str, Any] = {}
_LOCK = threading.Lock()
_INFERENCE_LOCK = threading.Lock()


# SD-Turbo 使用英文 CLIP 编码器；将常见中文摄影/场景/服装词映射为清晰英文提示，避免中文被丢弃
_ZH_EN_HINTS: tuple[tuple[str, str], ...] = (
    ('咖啡', 'cozy warm cafe interior background, warm tungsten bokeh lights'),
    ('暖光', 'warm golden ambient lighting'),
    ('海边', 'coastal seaside blue hour twilight ocean background'),
    ('蓝调', 'cinematic blue hour twilight lighting'),
    ('日落', 'warm sunset golden hour light'),
    ('公园', 'sunlit green park trees natural bokeh background'),
    ('园林', 'traditional Suzhou Chinese garden white wall bamboo courtyard'),
    ('新中式', 'modern Chinese collar embroidered jacket outfit'),
    ('梧桐', 'plane tree city street candid photography'),
    ('胶片', '35mm analog film grain soft warm color grading'),
    ('窗边', 'soft window side light indoor portrait'),
    ('城市暮色', 'urban evening dusk city lights bokeh background'),
    ('暮色', 'dusk twilight ambient city lights'),
    ('商务', 'tailored business suit and crisp shirt, modern office background'),
    ('西装', 'tailored dark business suit'),
    ('藏蓝', 'navy blue formal blazer outfit'),
    ('白衬衫', 'clean crisp white collared shirt'),
    ('休闲', 'relaxed casual knitwear or linen shirt'),
    ('丹宁', 'casual denim jacket'),
    ('学士服', 'black graduation gown and mortarboard cap, university campus background'),
    ('银杏', 'golden autumn ginkgo trees campus sunlight'),
    ('校园', 'university campus walkway natural daylight'),
    ('影棚', 'clean studio portrait softbox lighting'),
    ('暗色', 'moody dark studio backdrop rim lighting'),
    ('黑白', 'high contrast monochrome black and white studio portrait'),
    ('侧光', 'dramatic rim side lighting'),
    ('奶油', 'soft creamy warm studio backdrop'),
    ('河畔', 'sunny riverside outdoor natural daylight'),
    ('儿童', 'natural candid child portrait, age-appropriate casual clothes'),
    ('职业', 'professional corporate headshot portrait'),
    ('头像', 'natural lifestyle social profile portrait, environmental background'),
    ('写真', 'editorial lifestyle portrait photography, shallow depth of field'),
    ('微笑', 'gentle natural smile'),
)


def _to_diffusion_prompt(instruction: str, params: dict | None = None) -> str:
    """将中文创作指令转换为 SD-Turbo 英文 CLIP 可理解的摄影提示词，同时保留原有英文词。"""
    text = (instruction or '').strip()
    tags: list[str] = []
    for zh, en in _ZH_EN_HINTS:
        if zh in text and en not in tags:
            tags.append(en)
    category = (params or {}).get('category') or ''
    if not tags:
        cat_defaults = {
            'professional': 'professional business portrait, tailored suit, modern office studio lighting',
            'portrait': 'editorial natural lifestyle portrait, soft bokeh lighting, realistic skin texture',
            'avatar': 'natural lifestyle portrait avatar, warm environmental background, shallow depth of field',
            'graduation': 'graduation portrait wearing black academic gown and cap, sunny campus background',
            'children': 'natural candid child portrait, gentle daylight, age-appropriate casual outfit',
        }
        if category in cat_defaults:
            tags.append(cat_defaults[category])
    # 保留用户手写的英文片段
    ascii_words = ' '.join(re.findall(r'[A-Za-z][A-Za-z0-9,.\- ]{2,}', text)).strip()
    if ascii_words:
        tags.append(ascii_words)
    if not tags:
        return 'high quality photorealistic portrait photography, natural lighting, preserve facial identity'
    return ', '.join(tags) + ', photorealistic portrait, preserve original facial identity, sharp focus'
def diffusion_available() -> bool:
    """torch + diffusers 是否可用（只探测库，不触发权重下载）。"""
    try:
        from ..services.imaging import prepare_matting_runtime
        prepare_matting_runtime()
        import diffusers  # noqa: F401
        import torch  # noqa: F401
    except Exception:
        return False
    return True


def _resolve_model_source(model_id: str) -> str:
    """Resolve default SD-Turbo ID to backend/models/sd-turbo when prepared locally."""
    if model_id == "stabilityai/sd-turbo":
        bundled = BASE_DIR / "models" / "sd-turbo"
        if (bundled / "model_index.json").is_file():
            return str(bundled)
    return model_id


def weights_available(model_id: str) -> bool:
    """Check local SD pipeline components; never fetch weights over the network."""
    try:
        resolved = _resolve_model_source(model_id)
        directory = Path(resolved)
        if not directory.is_dir():
            from huggingface_hub import snapshot_download
            directory = Path(snapshot_download(resolved, local_files_only=True))
        index = json.loads((directory / 'model_index.json').read_text(encoding='utf-8'))
        for name in ('unet', 'vae', 'text_encoder'):
            if not index.get(name):
                return False
            component = directory / name
            if not (component / 'config.json').is_file():
                return False
            if not any(path.is_file() for suffix in ('*.safetensors', '*.bin')
                       for path in component.glob(suffix)):
                return False
        return ((directory / 'scheduler' / 'scheduler_config.json').is_file()
                and (directory / 'tokenizer' / 'tokenizer_config.json').is_file())
    except (OSError, ValueError, ImportError):
        return False


class LocalDiffusionProvider(ImageEditProvider):
    name = "local"

    def __init__(self) -> None:
        self.model_id = settings.LOCAL_DIFFUSION_MODEL
        self.device = settings.LOCAL_DIFFUSION_DEVICE

    @property
    def mock_mode(self) -> bool:
        return not (diffusion_available() and weights_available(self.model_id))

    # ------------------------------------------------------------------ #
    # 内部：懒加载已缓存权重；不自动下载，避免应用启动或请求触发大文件下载。
    # ------------------------------------------------------------------ #
    def _pipeline(self, kind: str):
        from ..services.imaging import prepare_matting_runtime
        prepare_matting_runtime()
        import torch
        from diffusers import AutoPipelineForImage2Image, AutoPipelineForText2Image

        key = f"{kind}:{self.model_id}:{self.device}"
        other_kind = 'img2img' if kind == 'txt2img' else 'txt2img'
        other_key = f'{other_kind}:{self.model_id}:{self.device}'
        with _LOCK:
            if key in _PIPELINES:
                return _PIPELINES[key]
            dtype = torch.float16 if self.device.startswith("cuda") else torch.float32
            factory = (
                AutoPipelineForText2Image if kind == "txt2img" else AutoPipelineForImage2Image
            )
            if other_key in _PIPELINES:
                # from_pipe reuses UNet/VAE/text encoder objects and weight
                # storage instead of loading a second FP32 model into RAM.
                pipe = factory.from_pipe(_PIPELINES[other_key])
            else:
                pipe = factory.from_pretrained(
                    _resolve_model_source(self.model_id), torch_dtype=dtype, local_files_only=True
                ).to(self.device)
            pipe.set_progress_bar_config(disable=True)
            _PIPELINES[key] = pipe
            return pipe

    def _save(self, image: Image.Image) -> str:
        name = f"local_{uuid.uuid4().hex[:8]}.png"
        image.save(settings.OUTPUT_DIR / name, dpi=(300, 300))
        return str(settings.OUTPUT_DIR / name)

    # ==================== 成员B 实现区（F38）====================

    def edit_image(self, image_path, instruction, params=None):
        """图生图：按指令改图（本地路线的换背景/换装/风格迁移），返回本地路径列表。

        params 支持：strength(0 或 0.125-1)、steps(1-8)、n(结果张数，F25 多方案)。
        小 strength 自动增加步数保证至少一个去噪步；0 返回原图像素的新文件。
        """
        if self.mock_mode:
            return [_mock_copy(image_path, "local_mock")]

        params = params or {}
        with Image.open(image_path) as image:
            init = image.convert("RGB")
        strength = float(params['strength']) if params.get('strength') is not None else 0.62
        count = max(1, min(4, int(params.get('n') or 1)))
        if strength == 0:
            return [self._save(init) for _ in range(count)]
        if not 0.125 <= strength <= 1:
            raise ValueError('SD-Turbo strength must be zero or between 0.125 and 1')
        # SD-Turbo recommends 512px. Bound memory for uploaded camera photos,
        # preserving their aspect ratio to within VAE's eight-pixel alignment.
        scale = min(1.0, 512 / max(init.size))
        size = tuple(max(8, min(512, round(side * scale / 8) * 8)) for side in init.size)
        if size != init.size:
            init = init.resize(size, Image.Resampling.LANCZOS)
        steps = max(math.ceil(1 / strength), max(1, min(8, int(params.get('steps') or 2))))
        pipe = self._pipeline("img2img")

        prompt = _to_diffusion_prompt(instruction, params)
        # Scheduler/timesteps are mutable and shared by from_pipe; serialize
        # calls so concurrent tasks cannot corrupt each other's inference.
        with _INFERENCE_LOCK:
            result = pipe(
                prompt=prompt,
                image=init,
                strength=strength,
                num_inference_steps=steps,
                guidance_scale=0.0,  # SD-Turbo 不使用 CFG
                num_images_per_prompt=count,
            )
        return [self._save(image) for image in result.images]

    def text_to_image(self, prompt, params=None):
        """文生图：生成本地模板/背景素材（F18–F20、F32 的本地路线）。"""
        if self.mock_mode:
            return []

        params = params or {}
        size = int(params.get("size") or 512)
        prompt = _to_diffusion_prompt(prompt, params)
        pipe = self._pipeline("txt2img")
        with _INFERENCE_LOCK:
            result = pipe(
                prompt=prompt,
                num_inference_steps=max(1, min(8, int(params.get("steps") or 2))),
                guidance_scale=0.0,
                height=size,
                width=size,
                num_images_per_prompt=max(1, min(4, int(params.get("n") or 1))),
            )
        return [self._save(image) for image in result.images]

    def check_quality(self, image_path, *, consent=False):
        """质检以本地 OpenCV 实现为准（F06/F07，见 services/photo_tools.py）。"""
        return {
            "passed": True,
            "face_count": 1,
            "issues": [],
            "method": "local-stub",
            "mock": True,
        }
