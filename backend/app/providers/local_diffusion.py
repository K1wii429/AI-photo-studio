"""本地引擎：轻量扩散模型（成员B 负责，F38）。

实现指引见 docs/AI照相馆-技术方案.md 第十三节：
  - diffusers + SD-Turbo（现成权重，CPU 可跑，1-4 步出图）
  - 文生图（模板/素材生成）、图生图（本地路线的指令编辑与风格迁移 F21）
  - F09 抠图的 rembg 实现见 services/imaging.py

依赖策略：torch/diffusers 属重依赖，放在 requirements-ml.txt（CI 不安装，保证 CI 轻量）。
未安装时 mock_mode=True，任务以 mock 结果完成并在 Task.mock 上打标记。
"""

from __future__ import annotations

import threading
import uuid
from typing import Any

from PIL import Image

from ..core.config import settings
from .base import ImageEditProvider
from .dashscope import _mock_copy

# 管线缓存：模型很重，同一进程内只加载一次
_PIPELINES: dict[str, Any] = {}
_LOCK = threading.Lock()


def diffusion_available() -> bool:
    """torch + diffusers 是否可用（只探测库，不触发权重下载）。"""
    try:
        import diffusers  # noqa: F401
        import torch  # noqa: F401
    except Exception:
        return False
    return True


class LocalDiffusionProvider(ImageEditProvider):
    name = "local"

    def __init__(self) -> None:
        self.model_id = settings.LOCAL_DIFFUSION_MODEL
        self.device = settings.LOCAL_DIFFUSION_DEVICE

    @property
    def mock_mode(self) -> bool:
        return not diffusion_available()

    # ------------------------------------------------------------------ #
    # 内部：懒加载管线（首次调用才下载/载入权重，避免拖慢应用启动）
    # ------------------------------------------------------------------ #
    def _pipeline(self, kind: str):
        import torch
        from diffusers import AutoPipelineForImage2Image, AutoPipelineForText2Image

        key = f"{kind}:{self.model_id}"
        with _LOCK:
            if key in _PIPELINES:
                return _PIPELINES[key]
            dtype = torch.float16 if self.device.startswith("cuda") else torch.float32
            factory = (
                AutoPipelineForText2Image if kind == "txt2img" else AutoPipelineForImage2Image
            )
            pipe = factory.from_pretrained(self.model_id, torch_dtype=dtype).to(self.device)
            pipe.set_progress_bar_config(disable=True)
            _PIPELINES[key] = pipe
            return pipe

    def _save(self, image: Image.Image) -> str:
        name = f"local_{uuid.uuid4().hex[:8]}.png"
        image.save(settings.OUTPUT_DIR / name)
        return str(settings.OUTPUT_DIR / name)

    # ==================== 成员B 实现区（F38）====================

    def edit_image(self, image_path, instruction, params=None):
        """图生图：按指令改图（本地路线的换背景/换装/风格迁移），返回本地路径列表。

        params 支持：strength(0-1，改图幅度)、steps(1-8，SD-Turbo 用 1-4)、n(结果张数，F25 多方案)
        """
        if self.mock_mode:
            return [_mock_copy(image_path, "local_mock")]

        params = params or {}
        pipe = self._pipeline("img2img")
        with Image.open(image_path) as image:
            init = image.convert("RGB")

        result = pipe(
            prompt=instruction or "high quality portrait photo",
            image=init,
            strength=float(params.get("strength") or 0.55),
            num_inference_steps=max(1, min(8, int(params.get("steps") or 2))),
            guidance_scale=0.0,  # SD-Turbo 不使用 CFG
            num_images_per_prompt=max(1, min(4, int(params.get("n") or 1))),
        )
        return [self._save(image) for image in result.images]

    def text_to_image(self, prompt, params=None):
        """文生图：生成本地模板/背景素材（F18–F20、F32 的本地路线）。"""
        if self.mock_mode:
            return []

        params = params or {}
        size = int(params.get("size") or 512)
        pipe = self._pipeline("txt2img")
        result = pipe(
            prompt=prompt,
            num_inference_steps=max(1, min(8, int(params.get("steps") or 2))),
            guidance_scale=0.0,
            height=size,
            width=size,
            num_images_per_prompt=max(1, min(4, int(params.get("n") or 1))),
        )
        return [self._save(image) for image in result.images]

    def check_quality(self, image_path):
        """质检以本地 OpenCV 实现为准（F06/F07，见 services/photo_tools.py）。"""
        return {
            "passed": True,
            "face_count": 1,
            "issues": [],
            "method": "local-stub",
            "mock": True,
        }
