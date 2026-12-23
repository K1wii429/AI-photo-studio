"""本地图像处理（成员B）：F09 抠图、F10 背景合成、F11 美颜、F13 肤色光照。

⚠️ 重要约定：读写图片文件一律用 PIL（支持中文路径），OpenCV 只处理内存中的 ndarray。
   原因见 docs/开发环境注意事项.md 第 3 条——OpenCV 在 Windows 上打不开含中文的路径。

依赖策略：rembg 属于重依赖（放 requirements-ml.txt，CI 不装）。
未安装时抠图自动降级为 mock，保证全链路可演示、CI 不因缺依赖而红。
"""

from __future__ import annotations

import ctypes
import io
import os
import uuid
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

from ..core.config import settings

# 证件照/影楼常用底色（F10 与 F17 共用）
SOLID_COLORS: dict[str, tuple[int, int, int]] = {
    "white": (255, 255, 255),
    "blue": (67, 142, 219),
    "red": (211, 47, 47),
    "gray": (240, 240, 240),
}
_GRADIENT_TOP = (252, 252, 254)
_GRADIENT_BOTTOM = (196, 205, 216)

_IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}


@lru_cache(maxsize=1)
def prepare_matting_runtime():
    """Preload Windows MSVC libraries before importing ONNX under Conda."""
    if os.name != 'nt':
        return ()
    system_dir = Path(os.environ.get('WINDIR', r'C:\Windows')) / 'System32'
    return tuple(ctypes.WinDLL(str(system_dir / name)) for name in (
        'vcruntime140.dll', 'vcruntime140_1.dll', 'msvcp140.dll',
    ))


# --------------------------------------------------------------------------- #
# 基础工具
# --------------------------------------------------------------------------- #
def _save(image: Image.Image, prefix: str, suffix: str = ".png") -> str:
    """保存到输出目录，返回前端可直接访问的 Web 路径。"""
    suffix = suffix if suffix in _IMAGE_SUFFIXES else ".jpg"
    name = f"{prefix}_{uuid.uuid4().hex[:8]}{suffix}"
    if suffix in {".jpg", ".jpeg"}:
        image.convert("RGB").save(settings.OUTPUT_DIR / name, quality=95, dpi=(300, 300))
    else:
        image.save(settings.OUTPUT_DIR / name, dpi=(300, 300))
    return f"/files/outputs/{name}"


def rembg_available() -> bool:
    """rembg（含 onnxruntime）是否可用。"""
    try:
        prepare_matting_runtime()
        import rembg  # noqa: F401
    except Exception:
        return False
    return True


def _open_rgb(image_path: str) -> Image.Image:
    with Image.open(image_path) as image:
        return image.convert("RGB")


# --------------------------------------------------------------------------- #
# F09 智能抠图
# --------------------------------------------------------------------------- #
@lru_cache(maxsize=1)
def _rembg_session():
    """缓存 rembg 会话：u2net 权重约 176MB，每次调用都新建会话会反复重载模型。"""
    prepare_matting_runtime()
    from rembg import new_session

    return new_session("u2net")


def refine_hair_edges(foreground: Image.Image) -> Image.Image:
    """F14 发型与发丝边缘去溢色精修：消除发丝半透明边缘的原背景残色并平滑过渡。"""
    import cv2

    rgba = np.asarray(foreground.convert("RGBA")).astype(np.float32)
    rgb = rgba[..., :3]
    alpha = rgba[..., 3] / 255.0

    # 提取确信主体区域（alpha >= 0.85），通过模糊扩散估计发丝真实前景颜色
    solid = (alpha >= 0.85).astype(np.float32)
    if float(solid.sum()) < 64:
        return foreground.convert("RGBA")

    weighted = rgb * solid[..., None]
    blurred_rgb = cv2.GaussianBlur(weighted, (0, 0), 5.0)
    blurred_w = cv2.GaussianBlur(solid, (0, 0), 5.0)
    valid = blurred_w > 1e-3
    estimated = rgb.copy()
    estimated[valid] = blurred_rgb[valid] / blurred_w[valid, None]

    # 仅在发丝半透明过渡带（0.02 < alpha < 0.96）执行去溢色替换
    edge_mask = ((alpha > 0.02) & (alpha < 0.96)).astype(np.float32)
    blend = (edge_mask * (1.0 - alpha) * 0.85)[..., None]
    decontaminated = rgb * (1.0 - blend) + estimated * blend

    # 对边缘 alpha 做轻微保边羽化，减少锯齿飞发断层
    smooth_alpha = cv2.GaussianBlur(alpha, (0, 0), 0.75)
    refined_alpha = np.where(edge_mask > 0.5, alpha * 0.65 + smooth_alpha * 0.35, alpha)
    out = np.concatenate(
        [np.clip(decontaminated, 0, 255), np.clip(refined_alpha * 255.0, 0, 255)[..., None]],
        axis=2,
    )
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def run_matting(
    image_path: str,
    *,
    refine_edges: bool = True,
    hair_refine: bool = False,
) -> tuple[str, bool]:
    """F09 人像抠图 → 透明底 PNG。返回 (Web 路径, 是否 mock)。

    验收标准：输入人像照片，输出人物与背景分离的透明底 PNG。
    refine_edges：开启边缘后处理，发丝边缘更干净（略慢）。
    hair_refine：F14 开启发丝边缘颜色去溢色与平滑过渡精修。
    """
    if not rembg_available():
        # 降级：原图转 PNG，前端仍能跑通流程，响应里 mock=True 会明确标注
        with Image.open(image_path) as image:
            return _save(image.convert("RGBA"), "matting_mock"), True

    from rembg import remove

    with Image.open(image_path) as image:
        cutout = remove(
            image.convert("RGB"), post_process_mask=refine_edges, session=_rembg_session()
        )

    if not isinstance(cutout, Image.Image):  # 兼容返回 bytes 的旧版本 rembg
        cutout = Image.open(io.BytesIO(cutout))
    rgba = cutout.convert("RGBA")
    if hair_refine:
        rgba = refine_hair_edges(rgba)
    return _save(rgba, "matting"), False


# --------------------------------------------------------------------------- #
# F11 美颜 + F13 肤色光照
# --------------------------------------------------------------------------- #
def render_beautify_image(
    image: Image.Image,
    *,
    smooth: int = 4,
    brightness: int = 0,
    contrast: int = 0,
    whiten: int = 0,
    highlights: int = 0,
    shadows: int = 0,
    warmth: int = 0,
    saturation: int = 0,
    sharpness: int = 0,
) -> Image.Image:
    """内存版 F11/F13/F41 美颜与光影渲染，供实时预览与高清保存共用。"""
    smooth = int(np.clip(smooth, 0, 10))
    brightness = int(np.clip(brightness, -100, 100))
    contrast = int(np.clip(contrast, -100, 100))
    whiten = int(np.clip(whiten, 0, 10))
    highlights = int(np.clip(highlights, -100, 100))
    shadows = int(np.clip(shadows, -100, 100))
    warmth = int(np.clip(warmth, -100, 100))
    saturation = int(np.clip(saturation, -100, 100))
    sharpness = int(np.clip(sharpness, 0, 10))

    arr = np.asarray(image.convert("RGB")).astype(np.float32)
    out = arr
    if smooth > 0:
        alpha = 0.35 + 0.65 * (smooth / 10)
        out = arr * (1 - alpha) + _smooth_skin(arr, smooth) * alpha
    if whiten > 0:
        out = _whiten_skin(out, whiten / 10)
    if brightness or contrast:
        factor = 1.0 + contrast / 100.0
        out = (out - 128.0) * factor + 128.0 + brightness * 2.55

    if highlights or shadows:
        luminance = (out[..., 0] * .2126 + out[..., 1] * .7152 + out[..., 2] * .0722) / 255.0
        light_weight = np.clip((luminance - .35) / .65, 0, 1) ** 1.5
        dark_weight = np.clip((.65 - luminance) / .65, 0, 1) ** 1.5
        adjustment = (highlights * 1.28 * light_weight + shadows * 1.28 * dark_weight)[..., None]
        out = out + adjustment
    if warmth:
        out = out + np.array([.38, .08, -.38], dtype=np.float32) * warmth
    if saturation:
        import cv2
        hsv = cv2.cvtColor(np.clip(out, 0, 255).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
        hsv[..., 1] = np.clip(hsv[..., 1] * (1 + saturation / 100.0), 0, 255)
        out = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB).astype(np.float32)
    if sharpness:
        import cv2
        clipped = np.clip(out, 0, 255).astype(np.float32)
        blurred = cv2.GaussianBlur(clipped, (0, 0), 1.1)
        out = clipped + (clipped - blurred) * (sharpness / 10.0 * .75)

    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


def beautify(
    image_path: str,
    *,
    smooth: int = 4,
    brightness: int = 0,
    contrast: int = 0,
    whiten: int = 0,
    highlights: int = 0,
    shadows: int = 0,
    warmth: int = 0,
    saturation: int = 0,
    sharpness: int = 0,
) -> str:
    """F11 智能美颜 + F13 肤色光照。参数与前端滑杆一一对应（F23 直接透传）。"""
    suffix = Path(image_path).suffix.lower()
    with Image.open(image_path) as image:
        result = render_beautify_image(
            image,
            smooth=smooth,
            brightness=brightness,
            contrast=contrast,
            whiten=whiten,
            highlights=highlights,
            shadows=shadows,
            warmth=warmth,
            saturation=saturation,
            sharpness=sharpness,
        )
    return _save(result, "beauty", suffix)


def _smooth_skin(arr: np.ndarray, strength: int) -> np.ndarray:
    """保边磨皮（双边滤波）。检测到人脸时只作用于人脸区域，避免背景糊掉。"""
    import cv2

    rgb = np.clip(arr, 0, 255).astype(np.uint8)
    diameter = 5 + 2 * strength
    sigma = 20 + 12 * strength
    smoothed = cv2.bilateralFilter(rgb, diameter, sigma, sigma).astype(np.float32)

    mask = _face_mask(rgb)
    if mask is None:
        # 未检测到人脸：全图轻度磨皮（强度打 6 折，防止背景失去质感）
        return arr * 0.4 + smoothed * 0.6

    feather = mask.astype(np.float32) / 255.0
    feather = cv2.GaussianBlur(feather, (0, 0), max(3.0, diameter / 2))
    feather = feather[..., None]
    return arr * (1 - feather) + smoothed * feather


def _face_mask(rgb: np.ndarray) -> np.ndarray | None:
    """用人脸检测框生成椭圆蒙版（比矩形自然）。检测不到返回 None。"""
    import cv2

    from .photo_tools import detector  # 复用 F06 已修好中文路径坑的检测器

    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    faces = detector().detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40))
    if len(faces) == 0:
        return None

    mask = np.zeros(gray.shape, dtype=np.uint8)
    height, width = gray.shape
    for x, y, w, h in faces:
        # 向外扩一圈，覆盖额头/下巴/脸颊
        cx, cy = x + w / 2, y + h / 2
        axes = (int(w * 0.82), int(h * 1.05))
        center = (int(cx), int(min(max(cy + h * 0.05, 0), height)))
        cv2.ellipse(mask, center, axes, 0, 0, 360, 255, -1)
    return mask


def _whiten_skin(arr: np.ndarray, amount: float) -> np.ndarray:
    """F13 肤色提亮：LAB 空间抬 L 通道、轻微收 a/b 通道（去黄去红）。"""
    import cv2

    rgb = np.clip(arr, 0, 255).astype(np.uint8)
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    lab[..., 0] = np.clip(lab[..., 0] + 18.0 * amount, 0, 255)
    for channel in (1, 2):
        mean = lab[..., channel].mean()
        lab[..., channel] = mean + (lab[..., channel] - mean) * (1 - 0.25 * amount)
    return cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB).astype(np.float32)


# --------------------------------------------------------------------------- #
# F10 AI 背景替换（本地合成路线）
# --------------------------------------------------------------------------- #
@lru_cache(maxsize=4)
def _cached_preview_cutout(
    source: str, mtime_ns: int, file_size: int, max_side: int
) -> tuple[bytes, bool]:
    """按源文件版本缓存预览尺寸透明前景，避免调节背景参数时反复运行 U2-Net。"""
    from PIL import ImageOps

    with Image.open(source) as raw:
        img = ImageOps.exif_transpose(raw).convert("RGB")
        if max(img.size) > max_side:
            img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    if not rembg_available():
        buf = io.BytesIO()
        img.convert("RGBA").save(buf, "PNG")
        return buf.getvalue(), True
    from rembg import remove

    cutout = remove(img, post_process_mask=True, session=_rembg_session())
    if not isinstance(cutout, Image.Image):
        cutout = Image.open(io.BytesIO(cutout))
    buf = io.BytesIO()
    cutout.convert("RGBA").save(buf, "PNG")
    return buf.getvalue(), False


def compose_background_image(
    foreground: Image.Image,
    *,
    color: str = "white",
    background_image: str | None = None,
    tone_match: float = 0.7,
    shadow: bool = True,
    hair_refine: bool = False,
) -> Image.Image:
    """内存版 F10/F14 前景与背景合成。"""
    fg = refine_hair_edges(foreground) if hair_refine else foreground.convert("RGBA")
    canvas = _make_background(fg.size, color, background_image)
    canvas_arr = np.asarray(canvas).astype(np.float32)
    foreground_arr = np.asarray(fg).astype(np.float32)
    alpha = foreground_arr[..., 3:4] / 255.0

    if tone_match > 0:
        matched = _match_tone(foreground_arr[..., :3], alpha[..., 0], canvas_arr)
        foreground_arr[..., :3] = (
            foreground_arr[..., :3] * (1 - tone_match) + matched * tone_match
        )

    if shadow:
        canvas_arr = _apply_shadow(canvas_arr, alpha)

    composed = canvas_arr * (1 - alpha) + foreground_arr[..., :3] * alpha
    return Image.fromarray(np.clip(composed, 0, 255).astype(np.uint8), "RGB")


def preview_matting_or_background(
    image_path: str,
    *,
    mode: str,
    color: str = "white",
    background_image: str | None = None,
    tone_match: float = 0.7,
    shadow: bool = True,
    hair_refine: bool = False,
    max_side: int = 960,
) -> tuple[Image.Image, bool]:
    """实时预览专用：复用缓存前景快速渲染抠图或背景替换结果。"""
    src = Path(image_path)
    st = src.stat()
    matting_side = min(max_side, 720)
    png_bytes, is_mock = _cached_preview_cutout(str(src.resolve()), st.st_mtime_ns, st.st_size, matting_side)
    with Image.open(io.BytesIO(png_bytes)) as fg_raw:
        fg = fg_raw.convert("RGBA")
    if mode == "matting":
        if is_mock:
            return fg, True
        return (refine_hair_edges(fg) if hair_refine else fg), False
    if is_mock:
        return fg.convert("RGB"), True
    return compose_background_image(
        fg,
        color=color,
        background_image=background_image,
        tone_match=tone_match,
        shadow=shadow,
        hair_refine=hair_refine,
    ), False


def replace_background(
    image_path: str,
    *,
    color: str = "white",
    background_image: str | None = None,
    foreground_path: str | None = None,
    tone_match: float = 0.7,
    shadow: bool = True,
    hair_refine: bool = False,
) -> tuple[str, bool]:
    """F10 背景替换。返回 (Web 路径, 是否 mock)。

    参数：
        color            底色：white / blue / red / gray / gradient
        background_image 自定义背景图本地路径（优先于 color；按 cover 方式铺满）
        foreground_path  已抠好的透明底 PNG（F09 产物）；为空则现场抠图
        tone_match       前景与背景的色调协调强度 0-1（Reinhard 颜色迁移），消除贴图感
        shadow           是否添加落地投影（提升真实感）
        hair_refine      F14 是否对发丝半透明边缘执行去溢色精修

    返回 mock=True 表示原图未能分离人物（通常是未安装 rembg），结果等同原图。
    """
    is_mock = False

    if foreground_path is not None:
        with Image.open(foreground_path) as image:
            foreground = image.convert("RGBA")
    else:
        if not rembg_available():
            with Image.open(image_path) as image:
                return _save(image.convert("RGB"), "bg_mock", Path(image_path).suffix.lower()), True
        from rembg import remove

        with Image.open(image_path) as image:
            cutout = remove(image.convert("RGB"), post_process_mask=True, session=_rembg_session())
        foreground = (
            cutout if isinstance(cutout, Image.Image) else Image.open(io.BytesIO(cutout))
        ).convert("RGBA")

    if hair_refine:
        foreground = refine_hair_edges(foreground)

    canvas = _make_background(foreground.size, color, background_image)
    canvas_arr = np.asarray(canvas).astype(np.float32)
    foreground_arr = np.asarray(foreground).astype(np.float32)
    alpha = foreground_arr[..., 3:4] / 255.0

    if tone_match > 0:
        matched = _match_tone(foreground_arr[..., :3], alpha[..., 0], canvas_arr)
        foreground_arr[..., :3] = (
            foreground_arr[..., :3] * (1 - tone_match) + matched * tone_match
        )

    if shadow:
        canvas_arr = _apply_shadow(canvas_arr, alpha)

    composed = canvas_arr * (1 - alpha) + foreground_arr[..., :3] * alpha
    result = Image.fromarray(np.clip(composed, 0, 255).astype(np.uint8), "RGB")
    return _save(result, "bg", ".jpg"), is_mock


def _make_background(
    size: tuple[int, int], color: str, background_image: str | None
) -> Image.Image:
    """生成目标尺寸的背景：自定义图 cover 铺满，或纯色/渐变。"""
    width, height = size

    if background_image:
        with Image.open(background_image) as image:
            background = image.convert("RGB")
        scale = max(width / background.width, height / background.height)
        resized = background.resize(
            (max(1, round(background.width * scale)), max(1, round(background.height * scale))),
            Image.LANCZOS,
        )
        left = (resized.width - width) // 2
        top = (resized.height - height) // 2
        return resized.crop((left, top, left + width, top + height))

    if color == "gradient":
        ramp = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
        top = np.array(_GRADIENT_TOP, dtype=np.float32)
        bottom = np.array(_GRADIENT_BOTTOM, dtype=np.float32)
        column = top[None, :] * (1 - ramp) + bottom[None, :] * ramp
        gradient = np.repeat(column[:, None, :], width, axis=1)
        return Image.fromarray(gradient.astype(np.uint8), "RGB")

    rgb = SOLID_COLORS.get(color, SOLID_COLORS["white"])
    return Image.new("RGB", size, rgb)


def _match_tone(foreground_rgb: np.ndarray, alpha: np.ndarray, background_rgb: np.ndarray) -> np.ndarray:
    """色调协调：让前景（人物）的色偏向背景靠拢，消除"贴图感"。

    实现要点（不同于教科书版 Reinhard）：
      - 只迁移**均值位移**（色偏），并对位移做 ±12 的钳制
      - 标准差只做 [0.85, 1.2] 的轻微调整
    原因：影楼/证件照背景常是纯色，其标准差为 0，若直接把前景标准差对齐到 0，
    人物会被压成一块平色。这里保证人物的层次与质感不被破坏。
    """
    import cv2

    selected = alpha > 0.05
    if selected.sum() < 64:  # 人物区域太小，不动它
        return foreground_rgb

    fg_lab = cv2.cvtColor(np.clip(foreground_rgb, 0, 255).astype(np.uint8), cv2.COLOR_RGB2LAB)
    bg_lab = cv2.cvtColor(np.clip(background_rgb, 0, 255).astype(np.uint8), cv2.COLOR_RGB2LAB)
    fg_lab = fg_lab.astype(np.float32)
    bg_lab = bg_lab.astype(np.float32)

    out = fg_lab.copy()
    for channel in range(3):
        values = fg_lab[..., channel][selected]
        fg_mean, fg_std = float(values.mean()), float(values.std())
        bg_mean, bg_std = float(bg_lab[..., channel].mean()), float(bg_lab[..., channel].std())
        if fg_std < 1e-3:
            continue
        shift = float(np.clip(bg_mean - fg_mean, -12.0, 12.0))
        scale = float(np.clip(bg_std / fg_std, 0.85, 1.2))
        out[..., channel] = (fg_lab[..., channel] - fg_mean) * scale + fg_mean + shift

    rgb = cv2.cvtColor(np.clip(out, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)
    return rgb.astype(np.float32)


def _apply_shadow(background_rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """从 alpha 生成投影：下移 + 高斯模糊，再把背景压暗，做出"人站在背景前"的落地感。"""
    import cv2

    alpha = np.asarray(alpha)
    if alpha.ndim == 3:  # 合成用的 alpha 形状是 (H, W, 1)，这里需要二维
        alpha = alpha[..., 0]
    height, width = alpha.shape
    offset = max(2, int(height * 0.012))
    shadow = np.zeros_like(alpha)
    if offset < height:
        shadow[offset:, :] = alpha[: height - offset, :]
    sigma = max(3.0, height * 0.012)
    shadow = cv2.GaussianBlur(shadow, (0, 0), sigma)
    shadow = np.clip(shadow * 0.45, 0, 1)[..., None]
    return background_rgb * (1 - shadow)
