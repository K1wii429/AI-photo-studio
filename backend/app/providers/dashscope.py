"""云端引擎：阿里云百炼（成员C 负责，F37）。

实现指引见 docs/AI照相馆-技术方案.md 第十二节：
  - 编辑：qwen-image-edit-plus（¥0.2/张，支持多图输入做换脸参考）
  - 文生图：qwen-image-2.0
  - 质检：qwen3-vl-plus

未配置 DASHSCOPE_API_KEY 时自动进入 mock 模式（复制原图当结果），
保证整条链路可以先跑通——符合分工表"外部服务未接入时注明模拟方式"。
"""
import shutil
import uuid
from pathlib import Path

from ..core.config import settings
from .base import ImageEditProvider


def _mock_copy(src: str, tag: str = "mock") -> str:
    """Mock：把原图复制到输出目录当作结果，让链路可演示。"""
    dest = settings.OUTPUT_DIR / f"{tag}_{uuid.uuid4().hex[:8]}{Path(src).suffix or '.jpg'}"
    shutil.copy(src, dest)
    return str(dest)


class DashScopeProvider(ImageEditProvider):
    name = "cloud"

    def __init__(self) -> None:
        self.api_key = settings.DASHSCOPE_API_KEY
        self.edit_model = settings.QWEN_IMAGE_EDIT_MODEL
        self.t2i_model = settings.QWEN_TEXT_TO_IMAGE_MODEL
        self.vl_model = settings.QWEN_VL_CHECK_MODEL

    @property
    def mock_mode(self) -> bool:
        return not self.api_key or self.api_key.startswith("sk-xxx")

    # ==================== 成员C 实现区（F37）====================

    def edit_image(self, image_path, instruction, params=None):
        if self.mock_mode:
            return [_mock_copy(image_path, "cloud_mock")]
        # TODO(成员C)：实现百炼调用，示例形状——
        #   import dashscope
        #   content = [{"image": f"file://{image_path}"}, {"text": instruction}]
        #   ref = (params or {}).get("template_image")     # 换脸参考图（毕业照模板）
        #   if ref:
        #       content.insert(0, {"image": f"file://{ref}"})
        #   result = dashscope.MultiModalConversation.call(
        #       api_key=self.api_key, model=self.edit_model,
        #       messages=[{"role": "user", "content": content}],
        #   )
        #   把返回 URL 下载到 settings.OUTPUT_DIR，返回本地路径
        raise NotImplementedError("成员C：在此实现 qwen-image-edit-plus 调用")

    def text_to_image(self, prompt, params=None):
        if self.mock_mode:
            return [_mock_copy(str(settings.UPLOAD_DIR / "placeholder.jpg"), "t2i_mock")] \
                if (settings.UPLOAD_DIR / "placeholder.jpg").exists() else []
        # TODO(成员C)：qwen-image-2.0 文生图
        raise NotImplementedError("成员C：在此实现文生图调用")

    def check_quality(self, image_path):
        if self.mock_mode:
            return {"passed": True, "face_count": 1, "issues": [], "mock": True}
        # TODO(成员C)：qwen3-vl-plus 质检——把图片与提示词发给 VL 模型，
        # 让它判断：是否正脸/单人/清晰/无遮挡，返回 JSON（F06/F07）。
        raise NotImplementedError("成员C：在此实现 VL 质检调用")
