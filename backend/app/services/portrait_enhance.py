"""F12 五官精修、F15 服装替换预设、F16 姿态优化、F21 本地风格迁移、F44 局部修瑕。

所有文件读写通过 Pillow 完成（兼容 Windows 中文路径），几何与像素算法在内存 NumPy/OpenCV 中执行。
"""

from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from . import imaging
from .face_landmarks import FaceQualityUnavailable, inspect_landmarks
from .imaging import _save
from .photo_tools import inspect_image

# MediaPipe 478 点关键轮廓索引
_LEFT_EYE_RING = [33, 246, 161, 160, 159, 158, 157, 173, 133, 155, 154, 153, 145, 144, 163, 7]
_RIGHT_EYE_RING = [362, 398, 384, 385, 386, 387, 388, 466, 263, 249, 390, 373, 374, 380, 381, 382]
_LIPS_OUTER = [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291, 375, 321, 405, 314, 17, 84, 181, 91, 146]
_LEFT_JAW = [234, 93, 132, 58, 172, 136, 150]
_RIGHT_JAW = [454, 323, 361, 288, 397, 365, 379]

STYLE_PRESETS: dict[str, dict[str, str]] = {
    "film_warm": {
        "name": "复古胶片暖调",
        "description": "琥珀暖光、青绿暗部与细腻胶片颗粒，保留人物自然质感",
    },
    "studio_bw": {
        "name": "黑白影棚肖像",
        "description": "高反差经典影棚黑白调，提亮人像肤色并突出光影层次",
    },
    "oil_paint": {
        "name": "古典油画质感",
        "description": "柔化笔触与厚重色彩融合，同时保持面部五官清晰可辨",
    },
    "watercolor": {
        "name": "清透水彩插画",
        "description": "轻盈保边平滑与柔和淡彩线条，呈现清透艺术插画感",
    },
    "new_chinese": {
        "name": "新中式雅韵",
        "description": "低饱和宣纸暖灰调与柔和暗角，适合汉服、新中式与校园人像",
    },
    "cyber_neon": {
        "name": "赛博霓虹光影",
        "description": "冷青与洋红双色氛围映射，增强高光边缘霓虹层次",
    },
}

OUTFIT_PRESETS: dict[str, dict[str, str]] = {
    "business_suit": {
        "name": "深色商务西装",
        "category": "professional",
        "template_file": "cn-career-office.webp",
        "instruction": "彻底替换原有服装为剪裁利落的深色商务西装与白衬衫，领口肩线自然衔接，严格保留原人物的真实五官、性别、年龄、发型与神态",
    },
    "white_shirt": {
        "name": "简洁白衬衫",
        "category": "professional",
        "template_file": "cn-idphoto-studio.webp",
        "instruction": "彻底替换原有服装为干净平整的纯白色翻领衬衫，领口肩线自然衔接，严格保留原人物的真实五官、性别、年龄、发型与神态",
    },
    "academic_gown": {
        "name": "黑色学士服",
        "category": "graduation",
        "template_file": "cn-graduation-ginkgo.webp",
        "instruction": "彻底替换原有服装为标准黑色学士服与垂布，结构规整，严格保留原人物的真实五官、性别、年龄、发型与神态",
    },
    "new_chinese": {
        "name": "现代新中式立领",
        "category": "portrait",
        "template_file": "cn-newchinese.png",
        "instruction": "彻底替换原有服装为素雅现代新中式立领盘扣服装，严格保留原人物的真实五官、性别、年龄、发型与神态",
    },
    "casual_knit": {
        "name": "质感针织休闲装",
        "category": "portrait",
        "template_file": "cn-portrait-garden-man.png",
        "instruction": "彻底替换原有服装为简洁柔软的纯色针织休闲上衣，严格保留原人物的真实五官、性别、年龄、发型与神态",
    },
}


def _open_rgb_array(image_path: str) -> tuple[np.ndarray, str]:
    suffix = Path(image_path).suffix.lower() or ".jpg"
    with Image.open(image_path) as image:
        rgb = np.asarray(ImageOps.exif_transpose(image).convert("RGB"))
    return rgb, suffix


def _radial_enlarge(
    map_x: np.ndarray,
    map_y: np.ndarray,
    center: tuple[float, float],
    radius: float,
    strength: float,
) -> None:
    """在局部圆形区域内做平滑径向放大（逆向映射到原图）。"""
    if strength <= 0 or radius < 4:
        return
    h, w = map_x.shape
    cx, cy = center
    x0 = max(0, int(math.floor(cx - radius)))
    x1 = min(w, int(math.ceil(cx + radius)) + 1)
    y0 = max(0, int(math.floor(cy - radius)))
    y1 = min(h, int(math.ceil(cy + radius)) + 1)
    if x1 <= x0 or y1 <= y0:
        return

    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dx = xx - cx
    dy = yy - cy
    dist2 = dx * dx + dy * dy
    r2 = float(radius * radius)
    mask = dist2 < r2
    if not np.any(mask):
        return
    # 最大放大系数受限于 0.16，避免五官畸变
    scale_k = 0.16 * strength
    factor = np.zeros_like(dist2)
    factor[mask] = (1.0 - dist2[mask] / r2) ** 2 * scale_k
    map_x[y0:y1, x0:x1] -= dx * factor
    map_y[y0:y1, x0:x1] -= dy * factor


def _local_translate(
    map_x: np.ndarray,
    map_y: np.ndarray,
    src: tuple[float, float],
    dst: tuple[float, float],
    radius: float,
) -> None:
    """局部平移形变（用于瘦脸与鼻翼微调），严格限制在半径范围内平滑衰减。"""
    if radius < 4:
        return
    h, w = map_x.shape
    sx, sy = src
    tx, ty = dst
    vx, vy = tx - sx, ty - sy
    if abs(vx) < 0.05 and abs(vy) < 0.05:
        return

    x0 = max(0, int(math.floor(sx - radius)))
    x1 = min(w, int(math.ceil(sx + radius)) + 1)
    y0 = max(0, int(math.floor(sy - radius)))
    y1 = min(h, int(math.ceil(sy + radius)) + 1)
    if x1 <= x0 or y1 <= y0:
        return

    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dx = xx - sx
    dy = yy - sy
    dist2 = dx * dx + dy * dy
    r2 = float(radius * radius)
    mask = dist2 < r2
    if not np.any(mask):
        return
    weight = np.zeros_like(dist2)
    weight[mask] = ((r2 - dist2[mask]) / (r2 - dist2[mask] + (vx * vx + vy * vy) + 1e-4)) ** 2
    weight[mask] *= (1.0 - dist2[mask] / r2)
    map_x[y0:y1, x0:x1] -= vx * weight
    map_y[y0:y1, x0:x1] -= vy * weight


def _polygon_mask(
    shape: tuple[int, int], pts: np.ndarray, blur_sigma: float, *, erode_px: int = 0
) -> np.ndarray:
    mask = np.zeros(shape, dtype=np.float32)
    cv2.fillPoly(mask, [np.rint(pts).astype(np.int32)], 1.0)
    if erode_px > 0:
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (erode_px * 2 + 1, erode_px * 2 + 1))
        mask = cv2.erode(mask, kernel)
    if blur_sigma > 0:
        mask = cv2.GaussianBlur(mask, (0, 0), blur_sigma)
    return np.clip(mask, 0.0, 1.0)[..., None]


@lru_cache(maxsize=8)
def _cached_landmarks_for_preview(
    source: str, mtime_ns: int, file_size: int, max_side: int
) -> tuple[tuple[int, int], tuple[tuple[float, float], ...]]:
    """按文件版本缓存预览尺寸的 478 个人脸关键点，拖动五官滑块时无需反复运行 MediaPipe。"""
    with Image.open(source) as raw:
        img = ImageOps.exif_transpose(raw).convert("RGB")
        if max_side > 0 and max(img.size) > max_side:
            img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        rgb = np.asarray(img)
    try:
        report = inspect_landmarks(rgb)
    except FaceQualityUnavailable as exc:
        raise ValueError(str(exc)) from None
    if report["face_count"] != 1 or len(report["landmarks"]) < 474:
        raise ValueError("五官精修需要清晰的单人正面人脸照片")
    pts = tuple((float(item["x"]), float(item["y"])) for item in report["landmarks"])
    return (rgb.shape[1], rgb.shape[0]), pts


def render_retouch_features_array(
    rgb: np.ndarray,
    pts: np.ndarray,
    *,
    eye_enlarge: int = 0,
    face_slim: int = 0,
    eye_brighten: int = 0,
    lip_enhance: int = 0,
    nose_refine: int = 0,
) -> tuple[Image.Image, dict[str, int]]:
    """F12 零偏色五官精修核心：仅几何微调 + LAB L 通道亮眼 + 内缩唇部柔和润泽。"""
    eye_enlarge = int(np.clip(eye_enlarge, 0, 100))
    face_slim = int(np.clip(face_slim, 0, 100))
    eye_brighten = int(np.clip(eye_brighten, 0, 100))
    lip_enhance = int(np.clip(lip_enhance, 0, 100))
    nose_refine = int(np.clip(nose_refine, 0, 100))

    h, w = rgb.shape[:2]
    map_y, map_x = np.mgrid[0:h, 0:w].astype(np.float32)

    # 1. 大眼微调
    if eye_enlarge > 0:
        strength = eye_enlarge / 100.0
        for iris_idx, inner_idx, outer_idx in ((468, 133, 33), (473, 362, 263)):
            eye_w = float(np.linalg.norm(pts[inner_idx] - pts[outer_idx]))
            _radial_enlarge(map_x, map_y, (float(pts[iris_idx, 0]), float(pts[iris_idx, 1])),
                            max(8.0, eye_w * 1.1), strength)

    # 2. 瘦脸微调：收窄半径并向面颊内侧收敛，减少耳外背景直线拉弯
    if face_slim > 0:
        strength = face_slim / 100.0
        face_w = float(np.linalg.norm(pts[234] - pts[454]))
        anchor = (pts[1] * 0.45 + pts[152] * 0.55)
        radius = max(10.0, face_w * 0.16)
        for jaw_group in (_LEFT_JAW, _RIGHT_JAW):
            for idx in jaw_group:
                src = pts[idx]
                direction = anchor - src
                dist = float(np.linalg.norm(direction))
                if dist > 1e-3:
                    shift = min(face_w * 0.036 * strength, dist * 0.065 * strength)
                    dst = src + (direction / dist) * shift
                    _local_translate(map_x, map_y, (float(src[0]), float(src[1])),
                                     (float(dst[0]), float(dst[1])), radius)

    # 3. 鼻翼收敛微调
    if nose_refine > 0:
        strength = nose_refine / 100.0
        nose_w = float(np.linalg.norm(pts[129] - pts[358]))
        nose_center = pts[4]
        radius = max(8.0, nose_w * 0.65)
        for idx in (129, 358):
            src = pts[idx]
            direction = nose_center - src
            dist = float(np.linalg.norm(direction))
            if dist > 1e-3:
                shift = min(nose_w * 0.075 * strength, dist * 0.11 * strength)
                dst = src + (direction / dist) * shift
                _local_translate(map_x, map_y, (float(src[0]), float(src[1])),
                                 (float(dst[0]), float(dst[1])), radius)

    if eye_enlarge > 0 or face_slim > 0 or nose_refine > 0:
        warped = cv2.remap(rgb, map_x, map_y, interpolation=cv2.INTER_LINEAR,
                           borderMode=cv2.BORDER_REFLECT_101).astype(np.float32)
    else:
        warped = rgb.astype(np.float32)

    # 4. 眼周提神：严格仅在 LAB 的 L（明度）通道做局部清晰度与微量提亮，且仅在眼部蒙版内混合，蒙版外零像素改动
    if eye_brighten > 0:
        strength = eye_brighten / 100.0
        eye_mask = np.maximum(
            _polygon_mask((h, w), pts[_LEFT_EYE_RING], 1.6),
            _polygon_mask((h, w), pts[_RIGHT_EYE_RING], 1.6),
        )[..., 0]
        lab = cv2.cvtColor(np.clip(warped, 0, 255).astype(np.uint8), cv2.COLOR_RGB2LAB).astype(np.float32)
        l_ch = lab[..., 0]
        l_blur = cv2.GaussianBlur(l_ch, (0, 0), 1.2)
        lab[..., 0] = np.clip(l_ch + (l_ch - l_blur) * (0.55 * strength) + 5.5 * strength, 0, 255)
        eye_rgb = cv2.cvtColor(lab.astype(np.uint8), cv2.COLOR_LAB2RGB).astype(np.float32)
        warped = warped * (1.0 - eye_mask[..., None]) + eye_rgb * eye_mask[..., None]

    # 5. 自然唇色润泽：内缩唇部蒙版防止溢出唇周皮肤，且仅在唇部蒙版内混合，蒙版外零像素改动
    if lip_enhance > 0:
        strength = lip_enhance / 100.0
        lip_mask = _polygon_mask((h, w), pts[_LIPS_OUTER], 1.5, erode_px=1)[..., 0]
        lab = cv2.cvtColor(np.clip(warped, 0, 255).astype(np.uint8), cv2.COLOR_RGB2LAB).astype(np.float32)
        lab[..., 0] = np.clip(lab[..., 0] + 2.5 * strength, 0, 255)
        lab[..., 1] = np.clip(lab[..., 1] + 6.5 * strength, 0, 255)
        lab[..., 2] = np.clip(lab[..., 2] + 1.2 * strength, 0, 255)
        lip_rgb = cv2.cvtColor(lab.astype(np.uint8), cv2.COLOR_LAB2RGB).astype(np.float32)
        warped = warped * (1.0 - lip_mask[..., None]) + lip_rgb * lip_mask[..., None]

    result = Image.fromarray(np.clip(warped, 0, 255).astype(np.uint8), "RGB")
    applied = {
        "eye_enlarge": eye_enlarge,
        "face_slim": face_slim,
        "eye_brighten": eye_brighten,
        "lip_enhance": lip_enhance,
        "nose_refine": nose_refine,
    }
    return result, applied


def retouch_features(
    image_path: str,
    *,
    eye_enlarge: int = 0,
    face_slim: int = 0,
    eye_brighten: int = 0,
    lip_enhance: int = 0,
    nose_refine: int = 0,
) -> tuple[str, dict[str, int]]:
    """F12 五官精修：基于 MediaPipe 478 关键点的零偏色局部形变、亮眼与自然润唇。"""
    rgb, suffix = _open_rgb_array(image_path)
    src = Path(image_path)
    st = src.stat()
    _, pts_tuple = _cached_landmarks_for_preview(str(src.resolve()), st.st_mtime_ns, st.st_size, 0)
    pts = np.asarray(pts_tuple, dtype=np.float32)
    result, applied = render_retouch_features_array(
        rgb,
        pts,
        eye_enlarge=eye_enlarge,
        face_slim=face_slim,
        eye_brighten=eye_brighten,
        lip_enhance=lip_enhance,
        nose_refine=nose_refine,
    )
    return _save(result, "retouch", suffix), applied


def _inscribed_rect_after_rotation(w: int, h: int, angle_deg: float) -> tuple[int, int]:
    """计算图像旋转后无黑边的最大轴对齐内接矩形尺寸。"""
    angle = math.radians(abs(angle_deg)) % math.pi
    if angle > math.pi / 2:
        angle = math.pi - angle
    if angle < 1e-4:
        return w, h
    sin_a, cos_a = math.sin(angle), math.cos(angle)
    width_is_longer = w >= h
    side_long, side_short = (w, h) if width_is_longer else (h, w)
    if side_short <= 2.0 * sin_a * cos_a * side_long or abs(sin_a - cos_a) < 1e-6:
        x = 0.5 * side_short
        wr, hr = (x / sin_a, x / cos_a) if width_is_longer else (x / cos_a, x / sin_a)
    else:
        cos_2a = cos_a * cos_a - sin_a * sin_a
        wr = (w * cos_a - h * sin_a) / cos_2a
        hr = (h * cos_a - w * sin_a) / cos_2a
    return max(64, int(math.floor(wr))), max(64, int(math.floor(hr)))


def render_pose_optimize_array(
    rgb: np.ndarray,
    *,
    auto_level: bool = True,
    center_face: bool = True,
    angle_override: float | None = None,
) -> tuple[Image.Image, float, float]:
    """内存版 F16 姿态扶正与人像居中渲染。"""
    quality = inspect_image(Image.fromarray(rgb, "RGB"))
    if quality["face_count"] != 1 or not quality["faces"]:
        raise ValueError("姿态优化需要清晰的单人正面人脸照片")

    roll_before = float(quality["metrics"].get("roll_degrees", 0.0))
    if angle_override is not None:
        applied_angle = float(np.clip(angle_override, -15.0, 15.0))
    elif auto_level:
        applied_angle = float(np.clip(-roll_before, -15.0, 15.0))
    else:
        applied_angle = 0.0

    h, w = rgb.shape[:2]
    work = rgb
    if abs(applied_angle) >= 0.25:
        matrix = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), applied_angle, 1.0)
        rotated = cv2.warpAffine(rgb, matrix, (w, h), flags=cv2.INTER_LANCZOS4,
                                 borderMode=cv2.BORDER_REFLECT_101)
        in_w, in_h = _inscribed_rect_after_rotation(w, h, applied_angle)
        x0 = (w - in_w) // 2
        y0 = (h - in_h) // 2
        work = rotated[y0:y0 + in_h, x0:x0 + in_w]

    if center_face:
        post_q = inspect_image(Image.fromarray(work, "RGB"))
        if post_q["faces"]:
            face = post_q["faces"][0]
            wh, ww = work.shape[:2]
            cx = face["x"] + face["width"] / 2.0
            cy = face["y"] + face["height"] / 2.0
            dx = cx - ww / 2.0
            dy = cy - wh * 0.40
            pad_x = int(min(abs(dx), ww * 0.14))
            pad_y = int(min(abs(dy), wh * 0.12))
            left = pad_x * 2 if dx > 0 else 0
            right = ww - (0 if dx > 0 else pad_x * 2)
            top = pad_y * 2 if dy > 0 else 0
            bottom = wh - (0 if dy > 0 else pad_y * 2)
            if right - left >= 128 and bottom - top >= 128:
                work = work[top:bottom, left:right]

    return Image.fromarray(work, "RGB"), round(roll_before, 2), round(applied_angle, 2)


def optimize_pose(
    image_path: str,
    *,
    auto_level: bool = True,
    center_face: bool = True,
    angle_override: float | None = None,
) -> tuple[str, float, float]:
    """F16 姿态智能优化：头部水平扶正旋转 + 无黑边裁剪 + 人像居中对齐。

    返回 (web_path, roll_before, applied_angle)。
    """
    rgb, suffix = _open_rgb_array(image_path)
    result, roll_before, applied_angle = render_pose_optimize_array(
        rgb, auto_level=auto_level, center_face=center_face, angle_override=angle_override
    )
    return _save(result, "pose", suffix), roll_before, applied_angle


def render_style_transfer_array(
    rgb: np.ndarray,
    *,
    style: str = "film_warm",
    intensity: float = 0.75,
) -> Image.Image:
    """内存版 F21 本地保身份艺术风格迁移。"""
    if style not in STYLE_PRESETS:
        raise ValueError(f"不支持的风格类型：{style}")
    intensity = float(np.clip(intensity, 0.0, 1.0))
    base = rgb.astype(np.float32)

    if style == "film_warm":
        norm = base / 255.0
        curved = np.clip(norm - 0.06 * np.sin(2.0 * math.pi * norm), 0.0, 1.0) * 255.0
        lum = (curved[..., 0] * 0.299 + curved[..., 1] * 0.587 + curved[..., 2] * 0.114) / 255.0
        styled = curved.copy()
        styled[..., 0] += 18.0 * lum + 4.0
        styled[..., 1] += 6.0 * lum + 2.0 * (1.0 - lum)
        styled[..., 2] += -14.0 * lum + 10.0 * (1.0 - lum)
    elif style == "studio_bw":
        gray = base[..., 0] * 0.42 + base[..., 1] * 0.43 + base[..., 2] * 0.15
        gray = np.clip((gray - 128.0) * 1.18 + 132.0, 0, 255)
        styled = np.repeat(gray[..., None], 3, axis=2)
    elif style == "oil_paint":
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        stylized = cv2.stylization(bgr, sigma_s=45, sigma_r=0.35)
        styled = cv2.cvtColor(stylized, cv2.COLOR_BGR2RGB).astype(np.float32)
    elif style == "watercolor":
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        smooth = cv2.edgePreservingFilter(bgr, flags=1, sigma_s=50, sigma_r=0.4)
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        edges = cv2.adaptiveThreshold(
            cv2.medianBlur(gray, 5), 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 9, 7
        )
        edge_factor = (0.78 + 0.22 * (edges.astype(np.float32) / 255.0))[..., None]
        styled = cv2.cvtColor(smooth, cv2.COLOR_BGR2RGB).astype(np.float32) * edge_factor + 8.0
    elif style == "new_chinese":
        hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV).astype(np.float32)
        hsv[..., 1] *= 0.68
        muted = cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8), cv2.COLOR_HSV2RGB).astype(np.float32)
        muted += np.array([10.0, 6.0, -4.0], dtype=np.float32)
        h, w = rgb.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        dist = np.sqrt(((xx - w / 2.0) / max(w / 2.0, 1.0)) ** 2
                       + ((yy - h / 2.0) / max(h / 2.0, 1.0)) ** 2)
        vignette = np.clip(1.0 - 0.22 * (dist ** 2), 0.72, 1.0)[..., None]
        styled = muted * vignette
    else:  # cyber_neon
        lum = (base[..., 0] * 0.299 + base[..., 1] * 0.587 + base[..., 2] * 0.114) / 255.0
        styled = base.copy()
        styled[..., 0] = base[..., 0] * 0.85 + (lum ** 1.3) * 65.0
        styled[..., 1] = base[..., 1] * 0.82 + (1.0 - lum) * 35.0
        styled[..., 2] = base[..., 2] * 0.90 + 42.0

    blended = base * (1.0 - intensity) + np.clip(styled, 0, 255) * intensity
    return Image.fromarray(np.clip(blended, 0, 255).astype(np.uint8), "RGB")


def apply_style_transfer(
    image_path: str,
    *,
    style: str = "film_warm",
    intensity: float = 0.75,
) -> str:
    """F21 本地保身份艺术风格迁移：6 种经典视觉风格即时渲染，严格保留人物特征。"""
    rgb, suffix = _open_rgb_array(image_path)
    result = render_style_transfer_array(rgb, style=style, intensity=intensity)
    return _save(result, f"style_{style}", suffix)


def render_blemish_heal_array(rgb: np.ndarray, spots: list[dict[str, float]]) -> Image.Image:
    """内存版 F44 局部修瑕。"""
    if not spots:
        return Image.fromarray(rgb, "RGB")
    h, w = rgb.shape[:2]
    mask = np.zeros((h, w), dtype=np.uint8)
    min_side = min(h, w)
    for spot in spots:
        x = int(round(float(np.clip(spot["x"], 0.0, 1.0)) * (w - 1)))
        y = int(round(float(np.clip(spot["y"], 0.0, 1.0)) * (h - 1)))
        r = max(2, int(round(float(np.clip(spot.get("radius", 0.02), 0.004, 0.08)) * min_side)))
        cv2.circle(mask, (x, y), r, 255, -1)

    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    inpainted = cv2.inpaint(bgr, mask, inpaintRadius=5, flags=cv2.INPAINT_TELEA)
    healed_rgb = cv2.cvtColor(inpainted, cv2.COLOR_BGR2RGB).astype(np.float32)

    feather = cv2.GaussianBlur(mask.astype(np.float32) / 255.0, (0, 0), 2.0)[..., None]
    blended = rgb.astype(np.float32) * (1.0 - feather) + healed_rgb * feather
    return Image.fromarray(np.clip(blended, 0, 255).astype(np.uint8), "RGB")


def blemish_heal(image_path: str, spots: list[dict[str, float]]) -> str:
    """F44 局部修瑕：基于归一化点击坐标与半径的精确 TELEA 修复与羽化融合。"""
    if not spots:
        raise ValueError("请至少标记一个需要修复的瑕疵区域")
    rgb, suffix = _open_rgb_array(image_path)
    result = render_blemish_heal_array(rgb, spots)
    return _save(result, "heal", suffix)


def render_local_preview(
    image_path: str,
    mode: str,
    params: dict,
    *,
    background_image: str | None = None,
    max_side: int = 960,
) -> tuple[Image.Image, dict]:
    """统一内存实时预览调度器：不落盘不写库，供滑块拖动即时反馈。"""
    if mode in ("matting", "background"):
        img, is_mock = imaging.preview_matting_or_background(
            image_path,
            mode=mode,
            color=str(params.get("color") or "white"),
            background_image=background_image,
            tone_match=float(params.get("tone_match", 0.7)),
            shadow=bool(params.get("shadow", True)),
            hair_refine=bool(params.get("hair_refine", False)),
            max_side=max_side,
        )
        return img, {"mock": is_mock}

    src = Path(image_path)
    with Image.open(src) as raw:
        pil = ImageOps.exif_transpose(raw).convert("RGB")
        if max(pil.size) > max_side:
            pil.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)

    if mode == "beautify":
        img = imaging.render_beautify_image(
            pil,
            smooth=int(params.get("smooth", 4)),
            brightness=int(params.get("brightness", 0)),
            contrast=int(params.get("contrast", 0)),
            whiten=int(params.get("whiten", 0)),
            highlights=int(params.get("highlights", 0)),
            shadows=int(params.get("shadows", 0)),
            warmth=int(params.get("warmth", 0)),
            saturation=int(params.get("saturation", 0)),
            sharpness=int(params.get("sharpness", 0)),
        )
        return img, {"mock": False}

    rgb = np.asarray(pil)
    if mode == "retouch":
        st = src.stat()
        _, pts_tuple = _cached_landmarks_for_preview(str(src.resolve()), st.st_mtime_ns, st.st_size, max_side)
        pts = np.asarray(pts_tuple, dtype=np.float32)
        img, _ = render_retouch_features_array(
            rgb,
            pts,
            eye_enlarge=int(params.get("eye_enlarge", 0)),
            face_slim=int(params.get("face_slim", 0)),
            eye_brighten=int(params.get("eye_brighten", 0)),
            lip_enhance=int(params.get("lip_enhance", 0)),
            nose_refine=int(params.get("nose_refine", 0)),
        )
        return img, {"mock": False}

    if mode == "heal":
        spots = params.get("spots") or []
        return render_blemish_heal_array(rgb, spots), {"mock": False}

    if mode == "pose":
        angle_override = params.get("angle_override")
        img, roll_before, applied_angle = render_pose_optimize_array(
            rgb,
            auto_level=bool(params.get("auto_level", True)),
            center_face=bool(params.get("center_face", True)),
            angle_override=float(angle_override) if angle_override is not None else None,
        )
        return img, {"mock": False, "roll_before": roll_before, "applied_angle": applied_angle}

    if mode == "style":
        img = render_style_transfer_array(
            rgb,
            style=str(params.get("style") or "film_warm"),
            intensity=float(params.get("intensity", 0.75)),
        )
        return img, {"mock": False}

    raise ValueError(f"不支持的预览模式：{mode}")
