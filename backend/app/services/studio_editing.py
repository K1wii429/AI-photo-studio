"""作品编辑复用真实抠图；预览与高清保存共享同一裁剪/背景处理。"""

import io
from functools import lru_cache
from pathlib import Path
from threading import Lock

from PIL import Image

from ..core.config import settings
from . import imaging
from .studio_images import BACKGROUNDS, adjust_image

_matting_lock = Lock()


@lru_cache(maxsize=4)
def _foreground(source: str, modified: int, size: int) -> bytes:
    """按源文件及其版本缓存 PNG，避免每次拖动参数都重新运行抠图。"""
    web_path, mock = imaging.run_matting(source)
    name = web_path.removeprefix('/files/outputs/')
    if not web_path.startswith('/files/outputs/') or Path(name).name != name:
        raise ValueError('抠图返回的图片路径无效')
    path = settings.OUTPUT_DIR / name
    if path.resolve() == Path(source).resolve():
        raise ValueError('抠图未返回独立前景')
    try:
        if mock:
            raise ValueError('真实抠图服务尚未就绪，无法更换背景')
        data = path.read_bytes()
        with Image.open(io.BytesIO(data)) as foreground:
            if foreground.mode != 'RGBA' or foreground.getchannel('A').getextrema()[0] == 255:
                raise ValueError('背景替换需要真实抠图的透明前景')
            if foreground.getchannel('A').getextrema()[1] == 0:
                raise ValueError('真实抠图未识别到前景，请尝试其他照片')
        return data
    finally:
        path.unlink(missing_ok=True)


def render_edit(source_path: str, params: dict) -> Image.Image:
    source = Path(source_path)
    with Image.open(source) as image:
        background = params.get('background', 'original')
        if background == 'original':
            result = adjust_image(image, params['brightness'], params['contrast'], params['beauty'])
        else:
            stat = source.stat()
            # 重叠的滑杆预览请求只运行一次重型抠图，不重复加载模型。
            with _matting_lock:
                data = _foreground(str(source.resolve()), stat.st_mtime_ns, stat.st_size)
            with Image.open(io.BytesIO(data)) as foreground:
                if foreground.size != image.size:
                    raise ValueError('抠图前景尺寸与原图不一致')
                adjusted = adjust_image(foreground, params['brightness'], params['contrast'],
                                        params['beauty']).convert('RGBA')
                adjusted.putalpha(foreground.getchannel('A'))
                canvas = Image.new('RGBA', image.size, (*BACKGROUNDS[background], 255))
                result = Image.alpha_composite(canvas, adjusted).convert('RGB')
        box = (round(image.width * params.get('crop_left', 0)),
               round(image.height * params.get('crop_top', 0)),
               round(image.width * (1 - params.get('crop_right', 0))),
               round(image.height * (1 - params.get('crop_bottom', 0))))
        if box[2] <= box[0] or box[3] <= box[1]:
            raise ValueError('裁剪区域过小，请减少裁剪比例')
        return result.crop(box)
