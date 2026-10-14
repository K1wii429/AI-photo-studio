"""Provider 抽象接口（F39 双引擎的契约，第 1 周冻结）。

成员B 实现 local（F38），成员C 实现 cloud（F37）。
所有方法返回【本地文件路径列表】，路径转换成 /files/outputs/... 由编排器统一处理。
"""
from abc import ABC, abstractmethod


class ImageEditProvider(ABC):
    """图像编辑引擎抽象基类。"""

    name: str = "base"

    @property
    @abstractmethod
    def mock_mode(self) -> bool:
        """本引擎当前是否只能给出 mock 结果（缺依赖/未配密钥）。

        前端与任务表据此提示"当前为模拟结果"（分工表要求：外部服务未接入时注明模拟方式）。
        """

    @abstractmethod
    def edit_image(
        self, image_path: str, instruction: str, params: dict | None = None
    ) -> list[str]:
        """指令编辑（F10 换背景 / F15 换装 / F21 风格迁移 / F12-F16 局部处理）。

        Args:
            image_path: 原图本地路径
            instruction: 编辑指令（中文自然语言）
            params: 附加参数（如参考脸图路径 template_image、强度等）
        Returns:
            生成图的本地路径列表（支持 F25 多方案：一次返回多张）
        """

    @abstractmethod
    def text_to_image(self, prompt: str, params: dict | None = None) -> list[str]:
        """文生图（F18-F20 写真/职业照模板、F32 素材生成）。"""

    @abstractmethod
    def check_quality(self, image_path: str, *, consent: bool = False) -> dict:
        """F06/F07 人脸检测与质量检测。

        consent 为原图上云授权；云端实现必须在发送照片前检查，本地实现不上传。

        Returns:
            {"passed": bool, "face_count": int, "issues": [str], "mock": bool}
        """
