"""成员C本地抠图实测：固定合成人像，输出规格、alpha统计及检查图，不调用云端。"""
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw

from app.core.config import settings
from app.services.imaging import run_matting
from app.services.studio_images import BACKGROUNDS, ID_SPECS, compose_id


def main():
    root = Path(__file__).resolve().parents[2]
    destination = settings.OUTPUT_DIR / 'memberC-matting-qa'
    destination.mkdir(exist_ok=True)
    samples = [
        ('professional', settings.TEMPLATE_DIR / 'professional-ai-01.png'),
        ('portrait', settings.TEMPLATE_DIR / 'portrait-ai-01.png'),
        ('longhair', root / 'frontend_prototype/public/images/hero-reference.png'),
    ]
    sheet = Image.new('RGB', (1200, 480 * len(samples)), '#252525')
    draw = ImageDraw.Draw(sheet)
    records = []
    for row, (name, source) in enumerate(samples):
        with Image.open(source) as image:
            image.thumbnail((768, 768))
            scaled = destination / f'{name}-input.png'
            image.save(scaled)
        web_path, mock = run_matting(str(scaled))
        if mock:
            raise RuntimeError('真实抠图未运行，不能记为验收通过')
        foreground = settings.OUTPUT_DIR / Path(web_path).name
        with Image.open(foreground) as image:
            image = image.convert('RGBA')
            alpha = image.getchannel('A')
            histogram = alpha.histogram()
            record = {'sample': name, 'input_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                      'mock': mock, 'alpha_extrema': alpha.getextrema(),
                      'transparent_pixels': histogram[0], 'partial_alpha_pixels': sum(histogram[1:255]),
                      'opaque_pixels': histogram[255], 'outputs': []}
            for spec, size in ID_SPECS.items():
                for color in BACKGROUNDS:
                    composed = compose_id(image, spec, color)
                    assert composed.size == size
                    output = destination / f'{name}-{spec}-{color}.jpg'
                    composed.save(output, quality=95, dpi=(300, 300))
                    with Image.open(output) as check:
                        assert check.info['dpi'] == (300, 300)
                    record['outputs'].append({'spec': spec, 'color': color, 'size': size,
                                              'dpi': [300, 300], 'sha256': hashlib.sha256(output.read_bytes()).hexdigest()})
            original = Image.open(scaled).convert('RGB')
            original.thumbnail((285, 420))
            sheet.paste(original, (10, row * 480 + 35))
            for index, color in enumerate(BACKGROUNDS, 1):
                preview = compose_id(image, 'small_two_inch', color)
                preview.thumbnail((285, 420))
                sheet.paste(preview, (index * 300 + 10, row * 480 + 35))
                draw.text((index * 300 + 10, row * 480 + 10), color, fill='white')
            draw.text((10, row * 480 + 10), name + ' / original', fill='white')
            records.append(record)
        foreground.rename(destination / f'{name}-alpha.png')
        print(name + ': real alpha, 9 outputs verified', flush=True)
    evidence = root / 'docs/verification/studentC'
    sheet.save(evidence / '2026-10-11-matting-contact.jpg', quality=88)
    (evidence / '2026-10-11-matting.json').write_text(
        json.dumps({'engine': 'rembg u2net', 'samples': records,
                    'scope': 'Local alpha and specification check; visual edge quality requires inspection. '
                             'Full-frame samples do not prove official ID-photo framing compliance.'},
                   ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
