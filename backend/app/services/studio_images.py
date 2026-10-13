"""成员 C：精确规格合成、编辑与打印/分享输出。"""

import math
import uuid
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

from ..core.config import settings

ID_SPECS = {
    'one_inch': (295, 413),
    'two_inch': (413, 579),
    'small_two_inch': (390, 567),
}
BACKGROUNDS = {'white': (255, 255, 255), 'blue': (67, 142, 219), 'red': (220, 50, 50)}


def compose_id(foreground: Image.Image, spec: str, background: str) -> Image.Image:
    if spec not in ID_SPECS or background not in BACKGROUNDS:
        raise ValueError('不支持的证件规格或底色')
    if foreground.mode != 'RGBA' or foreground.getchannel('A').getextrema()[0] == 255:
        raise ValueError('证件照换底需要真实透明前景，请完成抠图配置')
    if foreground.getchannel('A').getextrema()[1] == 0:
        raise ValueError('抠图未识别到人物前景，请尝试其他照片')
    fg = ImageOps.fit(foreground, ID_SPECS[spec], Image.Resampling.LANCZOS)
    canvas = Image.new('RGBA', fg.size, (*BACKGROUNDS[background], 255))
    return Image.alpha_composite(canvas, fg).convert('RGB')


def print_sheet(image: Image.Image) -> Image.Image:
    canvas = Image.new('RGB', (1795, 1205), 'white')
    w, h = image.size
    margin, gap = 35, 24
    cols = (canvas.width - margin * 2 + gap) // (w + gap)
    rows = (canvas.height - margin * 2 + gap) // (h + gap)
    if cols < 1 or rows < 1:
        raise ValueError('照片尺寸超出六寸排版范围')
    left = (canvas.width - (cols * w + (cols - 1) * gap)) // 2
    top = (canvas.height - (rows * h + (rows - 1) * gap)) // 2
    for row in range(rows):
        for col in range(cols):
            canvas.paste(image, (left + col * (w + gap), top + row * (h + gap)))
    return canvas


def adjust_image(image: Image.Image, brightness=1.0, contrast=1.0, beauty=0.0) -> Image.Image:
    if not all(math.isfinite(v) for v in (brightness, contrast, beauty)) or not (
        0.5 <= brightness <= 1.5 and 0.5 <= contrast <= 1.5 and 0 <= beauty <= 1
    ):
        raise ValueError('亮度/对比度范围为 0.5–1.5，美颜范围为 0–1')
    result = image.convert('RGB').copy()
    if beauty:
        pixels = np.array(result)
        smooth = cv2.bilateralFilter(pixels, 9, 75, 75)
        result = Image.fromarray(cv2.addWeighted(pixels, 1 - beauty, smooth, beauty, 0))
    result = ImageEnhance.Contrast(ImageEnhance.Brightness(result).enhance(brightness)).enhance(
        contrast
    )
    if 'A' in image.getbands():
        result.putalpha(image.getchannel('A'))
    return result


def share_image(image: Image.Image) -> Image.Image:
    result = image.convert('RGB').copy()
    result.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(result)
    font = ImageFont.load_default(size=max(12, min(32, result.width // 20)))
    text = 'AI PHOTO STUDIO'
    # Windows/Linux 系统字体可用时，显示中文品牌。
    for candidate in ('C:/Windows/Fonts/msyh.ttc', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'):
        if Path(candidate).is_file():
            font = ImageFont.truetype(candidate, max(12, min(32, result.width // 20)))
            if 'msyh' in candidate:
                text = 'AI照相馆'
            break
    box = draw.textbbox((0, 0), text, font=font)
    x, y = max(8, result.width - box[2] - 20), max(8, result.height - box[3] - 20)
    draw.rectangle((x - 8, y - 5, result.width, result.height), fill=(35, 35, 35))
    draw.text((x, y), text, fill='white', font=font)
    return result


def save_output(image: Image.Image, tag='studio', directory=None) -> str:
    directory = Path(directory) if directory is not None else settings.OUTPUT_DIR
    transparent = 'A' in image.getbands() and image.getchannel('A').getextrema()[0] < 255
    path = directory / f'{tag}_{uuid.uuid4().hex}.{ "png" if transparent else "jpg" }'
    if transparent:
        image.save(path, 'PNG', dpi=(300, 300))
    else:
        image.convert('RGB').save(path, 'JPEG', quality=95, dpi=(300, 300))
    return str(path)
