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
import threading
import uuid
from pathlib import Path
from typing import Any

from PIL import Image

from ..core.config import settings
from .base import ImageEditProvider
from .dashscope import _mock_copy

# 管线缓存：模型很重，同一进程内只加载一次
_PIPELINES: dict[str, Any] = {}
_LOCK = threading.Lock()
_INFERENCE_LOCK = threading.Lock()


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


def weights_available(model_id: str) -> bool:
    """Check local SD pipeline components; never fetch weights over the network."""
    try:
        directory = Path(model_id)
        if not directory.is_dir():
            from huggingface_hub import snapshot_download
            directory = Path(snapshot_download(model_id, local_files_only=True))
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
                    self.model_id, torch_dtype=dtype, local_files_only=True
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
        strength = float(params['strength']) if params.get('strength') is not None else 0.55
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

        # Scheduler/timesteps are mutable and shared by from_pipe; serialize
        # calls so concurrent tasks cannot corrupt each other's inference.
        with _INFERENCE_LOCK:
            result = pipe(
                prompt=instruction or "high quality portrait photo",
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
