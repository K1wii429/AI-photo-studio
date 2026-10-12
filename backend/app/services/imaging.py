"""本地图像处理：F09 抠图（成员B）+ OpenCV 预留（F11/F13 美颜光照）。

F09 验收标准：输入人像 → 输出透明底 PNG。
rembg 未安装时自动 mock（复制原图），装好即生效：
    pip install rembg onnxruntime
"""
import ctypes
import os
import shutil
import uuid
from functools import lru_cache
from pathlib import Path

from ..core.config import settings


@lru_cache(maxsize=1)
def prepare_matting_runtime():
    """Conda 自带旧 MSVC DLL 时，先加载 Windows 已安装的新运行库。"""
    if os.name != 'nt':
        return ()
    system_dir = Path(os.environ.get('WINDIR', r'C:\Windows')) / 'System32'
    return tuple(ctypes.WinDLL(str(system_dir / name)) for name in (
        'vcruntime140.dll', 'vcruntime140_1.dll', 'msvcp140.dll',
    ))


def run_matting(image_path: str) -> tuple[str, bool]:
    """人像抠图。返回 (输出图 Web 路径, 是否 mock)。"""
    try:
        prepare_matting_runtime()
        from PIL import Image  # type: ignore
        from rembg import new_session, remove  # type: ignore

        out_name = f"matting_{uuid.uuid4().hex[:8]}.png"
        out_path = settings.OUTPUT_DIR / out_name
        with open(image_path, "rb") as f:
            result = remove(f.read(), session=new_session('u2net'))
        Image.open(__import__("io").BytesIO(result)).save(out_path, format="PNG")
        return f"/files/outputs/{out_name}", False
    except ImportError:
        dest = settings.OUTPUT_DIR / f"matting_mock_{uuid.uuid4().hex[:8]}.png"
        shutil.copy(image_path, dest)
        return f"/files/outputs/{dest.name}", True


def adjust_tone(foreground_path: str, background_path: str) -> str:
    """F10 本地合成路线的前景/背景色调协调（成员B：Reinhard 颜色迁移，OpenCV）。

    TODO(成员B)：把前景匹配到背景的均值/方差，消除"贴图感"。
    """
    raise NotImplementedError("成员B：实现颜色迁移后，在 ai.py 的本地合成分支调用")


# ---- F11/F13 美颜与光照（成员B：OpenCV 实现区）----
def beautify(image_path: str, smooth: int = 0, brightness: int = 0) -> str:
    """磨皮(smooth 0-10) + 亮度(brightness -100~100)。mock 直接返回原图。"""
    # TODO(成员B)：双边滤波磨皮 + 亮度/白平衡，保存到 OUTPUT_DIR 并返回路径
    dest = settings.OUTPUT_DIR / f"beauty_mock_{uuid.uuid4().hex[:8]}{Path(image_path).suffix or '.jpg'}"
    shutil.copy(image_path, dest)
    return f"/files/outputs/{dest.name}"
