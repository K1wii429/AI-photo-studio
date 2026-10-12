"""学生1：图片校验、人脸和质量检测、按规格构图。"""

import io
import shutil
import tempfile
import uuid
import warnings
from pathlib import Path
from threading import local

import cv2
import numpy as np
from fastapi import HTTPException
from PIL import Image, ImageOps, UnidentifiedImageError

from ..core.config import settings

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
                return ImageOps.exif_transpose(image).convert("RGB")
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


def _load_cascade() -> cv2.CascadeClassifier:
    """加载正面人脸级联模型。

    注意：OpenCV 在 Windows 上打不开路径含中文/非 ASCII 字符的文件
    （项目目录是 D:\\软件工程 时必然踩到），直接加载会得到空分类器。
    因此直接加载失败时，把 XML 复制到 ASCII 临时目录再加载。
    """
    source = cv2.data.haarcascades + _CASCADE_NAME
    cascade = cv2.CascadeClassifier(source)
    if not cascade.empty():
        return cascade

    ascii_dir = Path(tempfile.gettempdir()) / "ai_photo_studio_cascades"
    ascii_dir.mkdir(parents=True, exist_ok=True)
    ascii_path = ascii_dir / _CASCADE_NAME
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


def check_image(path: str) -> dict:
    with Image.open(path) as image:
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
    issues = []
    if not faces:
        issues.append("未检测到正面人脸，请面向镜头、露出完整面部并重新拍摄")
    elif len(faces) > 1:
        issues.append("检测到多人，请上传仅包含一人的照片")
    if min(width, height) < 256:
        issues.append("照片分辨率不足，短边应至少为 256 像素")
    # 测量人脸区域，避免清晰背景掩盖面部模糊或面部曝光不足。
    region = small
    if len(faces) == 1:
        x, y, w, h = detected[0]
        region = small[y : y + h, x : x + w]
        f = faces[0]
        if f["width"] / width < 0.12:
            issues.append("人脸占比过小，请靠近镜头或使用更紧凑的人像照片")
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
        "method": "opencv",
        "metrics": {
            "sharpness": round(sharpness, 2),
            "brightness": round(brightness, 2),
            "width": width,
            "height": height,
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
    prefix = "/files/uploads/"
    if not web_path.startswith(prefix):
        raise ValueError("无效的照片路径")
    name = web_path.removeprefix(prefix)
    if not name or Path(name).name != name:
        raise ValueError("无效的照片路径")
    path = settings.UPLOAD_DIR / name
    if not path.is_file():
        raise HTTPException(404, "照片文件不存在，请重新上传")
    return str(path)
