"""本地引擎：轻量扩散模型（成员B 负责，F38）。

实现指引见 docs/AI照相馆-技术方案.md 第十三节：
  - diffusers + SD-Turbo / SD 1.5（现成权重，CPU 可跑）
  - 文生图 / 图生图 / 局部重绘
  - （F09 抠图的 rembg 实现在 services/imaging.py，不在此处）

未配置模型或推理库未安装时自动进入 mock 模式。
"""
import shutil
import uuid
from pathlib import Path

from ..core.config import settings
from .base import ImageEditProvider
from .dashscope import _mock_copy


class LocalDiffusionProvider(ImageEditProvider):
    name = "local"

    def __init__(self) -> None:
        self.model_id = settings.LOCAL_DIFFUSION_MODEL
        self.device = settings.LOCAL_DIFFUSION_DEVICE

    @property
    def mock_mode(self) -> bool:
        """TODO(成员B)：装好 diffusers 后改为探测权重是否已下载。"""
        return True

    # ==================== 成员B 实现区（F38）====================

    def edit_image(self, image_path, instruction, params=None):
        if self.mock_mode:
            return [_mock_copy(image_path, "local_mock")]
        # TODO(成员B)：diffusers 图生图（img2img），示例形状——
        #   from diffusers import AutoPipelineForImage2Image
        #   pipe = AutoPipelineForImage2Image.from_pretrained(
        #       self.model_id).to(self.device)
        #   out = pipe(prompt=instruction, image=load(image_path),
        #              strength=(params or {}).get("strength", 0.6))
        #   out.images[0].save(OUTPUT_DIR / f"local_{uuid4().hex}.png")
        raise NotImplementedError("成员B：在此实现 SD-Turbo 图生图")

    def text_to_image(self, prompt, params=None):
        if self.mock_mode:
            return []
        # TODO(成员B)：diffusers 文生图（AutoPipelineForText2Image）
        raise NotImplementedError("成员B：在此实现文生图")

    def check_quality(self, image_path):
        # 质检走云端 VL（C 的职责）；本地引擎可先用 OpenCV 做基础预筛（可选）
        return {"passed": True, "face_count": 1, "issues": [], "mock": True}
