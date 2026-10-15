"""Prepare the pinned, official CPU quality model; no runtime network access."""

import hashlib
from pathlib import Path
from urllib.request import urlopen

from app.core.config import settings
from app.services.face_landmarks import MODEL_SHA256, MODEL_URL


def prepare_model(destination: Path = settings.FACE_QUALITY_MODEL) -> Path:
    destination = Path(destination)
    if destination.is_file() and hashlib.sha256(destination.read_bytes()).hexdigest() == MODEL_SHA256:
        return destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix('.download')
    try:
        with urlopen(MODEL_URL, timeout=60) as response:
            content = response.read(5 * 1024 * 1024)
        if hashlib.sha256(content).hexdigest() != MODEL_SHA256:
            raise ValueError('官方模型文件校验失败，请检查网络后重新运行准备命令')
        temporary.write_bytes(content)
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination


if __name__ == '__main__':
    path = prepare_model()
    print(f'本地人脸质检模型已准备：{path} (SHA256 {MODEL_SHA256})')
