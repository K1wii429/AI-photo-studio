"""学生1：图片校验、人脸和质量检测、按规格构图。"""

import io
import math
import shutil
import tempfile
import uuid
import warnings
from pathlib import Path
from threading import local

import cv2
import numpy as np
from fastapi import HTTPException
from PIL import Image, ImageCms, ImageOps, UnidentifiedImageError

from ..core.config import settings
from .face_landmarks import FaceQualityUnavailable, inspect_landmarks

MAX_SIZE = 10 * 1024 * 1024
MAX_PIXELS = 24_000_000
SPECS = {
    "one_inch": (295, 413),
    "two_inch": (413, 579),
    "small_two_inch": (390, 567),
    "avatar": (512, 512),
    "portrait": (600, 800),
}


def decode_image(data: bytes) -> Image.Image:
    if not data:
        raise HTTPException(400, "图片内容为空")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as image:
                if image.format not in {"JPEG", "PNG", "WEBP"}:
                    raise HTTPException(400, "仅支持真实 JPG、PNG 或 WebP 图片")
                w, h = image.size
                if w * h > MAX_PIXELS or max(w, h) > 10000:
                    raise HTTPException(400, "图片过大：最多 2400 万像素，单边不超过 10000 像素")
                if min(w, h) < 128:
                    raise HTTPException(400, "图片宽高均须至少 128 像素")
                image.load()
                icc = image.info.get("icc_profile")
                transposed = ImageOps.exif_transpose(image)
                if icc and transposed.mode in {"RGB", "RGBA"}:
                    try:
                        src_profile = ImageCms.ImageCmsProfile(io.BytesIO(icc))
                        dst_profile = ImageCms.createProfile("sRGB")
                        converted = ImageCms.profileToProfile(
                            transposed, src_profile, dst_profile, outputMode="RGB"
                        )
                        if converted is not None:
                            return converted
                    except Exception:
                        pass
                return transposed.convert("RGB")
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ):
        raise HTTPException(400, "无法解码图片，请重新上传完整的 JPG、PNG 或 WebP 文件") from None


_detectors = local()

_CASCADE_NAME = "haarcascade_frontalface_default.xml"


def _load_cascade(name: str = _CASCADE_NAME) -> cv2.CascadeClassifier:
    """加载正面人脸级联模型。

    注意：OpenCV 在 Windows 上打不开路径含中文/非 ASCII 字符的文件
    （项目目录是 D:\\软件工程 时必然踩到），直接加载会得到空分类器。
    因此直接加载失败时，把 XML 复制到 ASCII 临时目录再加载。
    """
    source = cv2.data.haarcascades + name
    cascade = cv2.CascadeClassifier(source)
    if not cascade.empty():
        return cascade

    ascii_dir = Path(tempfile.gettempdir()) / "ai_photo_studio_cascades"
    ascii_dir.mkdir(parents=True, exist_ok=True)
    ascii_path = ascii_dir / name
    if not ascii_path.exists():
        shutil.copy(source, ascii_path)
    cascade = cv2.CascadeClassifier(str(ascii_path))
    if cascade.empty():
        raise RuntimeError("正面人脸检测模型未安装")
    return cascade


def detector():
    if getattr(_detectors, "cascade", None) is not None:
        return _detectors.cascade
    _detectors.cascade = _load_cascade()
    return _detectors.cascade


def eye_detector():
    if getattr(_detectors, "eyes", None) is None:
        _detectors.eyes = _load_cascade("haarcascade_eye_tree_eyeglasses.xml")
    return _detectors.eyes


def check_image(path: str) -> dict:
    with Image.open(path) as image:
        return inspect_image(image)


def inspect_image(image: Image.Image) -> dict:
    """Inspect a decoded frame in memory; camera guidance never writes source frames."""
    rgb = np.asarray(ImageOps.exif_transpose(image).convert("RGB"))
    height, width = rgb.shape[:2]
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    scale = min(1.0, 1000 / max(width, height))
    small = cv2.resize(gray, None, fx=scale, fy=scale) if scale < 1 else gray
    detected = detector().detectMultiScale(small, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40))
    faces = [
        dict(zip(("x", "y", "width", "height"), [round(int(v) / scale) for v in face], strict=True))
        for face in detected
    ]
    issues, warnings, landmarks = [], [], []
    advanced = None
    try:
        advanced = inspect_landmarks(rgb)
        issues.extend(advanced['issues'])
        landmarks = advanced['landmarks']
        # Use the existing wider OpenCV box for framing when both detectors agree.
        # A second detector's disagreement must never turn a rejected face into a pass.
        if len(faces) != advanced['face_count']:
            issues.append('人脸检测结果不一致，请正面拍摄并确保面部清晰无遮挡')
            if not faces:
                faces = advanced['faces']
    except FaceQualityUnavailable as exc:
        issues.append(str(exc))
    roll = None
    if not faces:
        issues.append("未检测到正面人脸，请面向镜头、露出完整面部并重新拍摄")
    elif len(faces) > 1:
        issues.append("检测到多人，请上传仅包含一人的照片")
    if min(width, height) < 256:
        issues.append("照片分辨率不足，短边应至少为 256 像素")
    # 测量人脸区域，避免清晰背景掩盖面部模糊或面部曝光不足。
    region = small
    if len(faces) == 1:
        f = faces[0]
        x, y, w, h = [round(f[key] * scale) for key in ('x', 'y', 'width', 'height')]
        region = small[y : y + h, x : x + w]
        if f["width"] / width < 0.12:
            issues.append("人脸占比过小，请靠近镜头或使用更紧凑的人像照片")
        if (f['x'] <= width * 0.015 or f['y'] <= height * 0.015
                or f['x'] + f['width'] >= width * 0.985
                or f['y'] + f['height'] >= height * 0.985):
            issues.append("人脸贴近画面边缘，请退后并保留完整面部与头部空间")
        upper_face = region[: max(1, round(h * 0.65)), :]
        eyes = eye_detector().detectMultiScale(upper_face, scaleFactor=1.1,
                                                minNeighbors=5, minSize=(10, 10))
        centers = [(ex + ew / 2, ey + eh / 2) for ex, ey, ew, eh in eyes]
        pairs = [(left, right) for left in centers for right in centers
                 if w * 0.22 <= right[0] - left[0] <= w * 0.8
                 and abs(right[1] - left[1]) <= h * 0.3]
        if pairs:
            left, right = max(pairs, key=lambda pair: pair[1][0] - pair[0][0])
            roll = math.degrees(math.atan2(right[1] - left[1], right[0] - left[0]))
            if advanced is None:
                landmarks = [{'name': name, 'x': round((x + eye[0]) / scale),
                              'y': round((y + eye[1]) / scale)}
                             for name, eye in [('left_eye', left), ('right_eye', right)]]
            if abs(roll) > 12:
                issues.append("头部倾斜较大，请摆正头部并平视镜头")
        else:
            issues.append("无法确认双眼清晰可见，请睁眼、露出双眼并正面拍摄；反光镜片也可能影响检测")
        warnings.append('遮挡检测为五官可见性与纹理初筛，不能保证识别所有口罩、手部、头发或反光遮挡')
    normalized = cv2.resize(region, (128, 128), interpolation=cv2.INTER_AREA)
    sharpness = float(cv2.Laplacian(normalized, cv2.CV_64F).var())
    brightness = float(region.mean())
    if sharpness < 35:
        issues.append("面部或照片较模糊，请保持镜头稳定后重拍")
    if brightness < 45:
        issues.append("照片过暗，请增加正面光照")
    elif brightness > 220:
        issues.append("照片过亮，请避免过曝和直射强光")
    return {
        "passed": not issues,
        "face_count": len(faces),
        "faces": faces,
        "issues": issues,
        "mock": False,
        "method": "mediapipe+opencv" if advanced is not None else "opencv+unavailable",
        "landmarks": landmarks,
        "warnings": warnings,
        "capabilities": {'face_box': True, 'eye_centers': True, 'roll': True,
                         'precise_landmarks': advanced is not None, 'identity': False,
                         'full_occlusion': False, 'occlusion_screening': True,
                         'eye_open_state': advanced is not None,
                         'head_pose': advanced is not None, 'face_completeness': True},
        "metrics": {
            "sharpness": round(sharpness, 2),
            "brightness": round(brightness, 2),
            "width": width,
            "height": height,
            **({'roll_degrees': round(roll, 2)} if roll is not None else {}),
            **(advanced['metrics'] if advanced is not None else {}),
        },
    }


def save_image(image: Image.Image, tag: str = "photo") -> str:
    name = f"{tag}_{uuid.uuid4().hex}.jpg"
    image.save(settings.UPLOAD_DIR / name, format="JPEG", quality=95, dpi=(300, 300))
    return f"/files/uploads/{name}"


def crop_image(path: str, spec: str, face: dict) -> tuple[Image.Image, dict]:
    target_w, target_h = SPECS[spec]
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image).convert("RGB")
    width, height = image.size
    ratio = target_w / target_h
    desired_h = face["height"] / (0.5 if spec == "avatar" else 0.42)
    crop_h = min(height, width / ratio, desired_h)
    crop_w = crop_h * ratio
    # 人脸中心位于画面纵向 38%，保留头顶和肩部。
    center_x = face["x"] + face["width"] / 2
    center_y = face["y"] + face["height"] / 2
    left = max(0, min(width - crop_w, center_x - crop_w / 2))
    top = max(0, min(height - crop_h, center_y - crop_h * (0.5 if spec == "avatar" else 0.38)))
    box = (round(left), round(top), round(left + crop_w), round(top + crop_h))
    return image.crop(box).resize((target_w, target_h), Image.Resampling.LANCZOS), {
        "x": box[0],
        "y": box[1],
        "width": box[2] - box[0],
        "height": box[3] - box[1],
    }


def local_photo_path(web_path: str) -> str:
    for prefix, directory in (("/files/uploads/", settings.UPLOAD_DIR),
                              ("/files/outputs/", settings.OUTPUT_DIR)):
        if not web_path.startswith(prefix):
            continue
        name = web_path.removeprefix(prefix)
        if not name or Path(name).name != name or '\\' in name:
            break
        path = directory / name
        if not path.is_file() or path.resolve().parent != directory.resolve():
            raise HTTPException(404, "照片文件不存在，请重新上传")
        return str(path)
    raise HTTPException(404, "照片文件路径无效，请重新上传")
