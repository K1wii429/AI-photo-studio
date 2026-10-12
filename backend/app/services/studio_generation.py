"""成员 C：证件照确定性合成与人物场景生成。"""

from pathlib import Path

from PIL import Image, ImageOps

from ..core.config import settings
from . import imaging
from .photo_tools import check_image, crop_image
from .studio_images import BACKGROUNDS, ID_SPECS, adjust_image, compose_id, save_output

SCENARIOS = {
    'professional': '生成自然真实的职业形象照，正式商务服装，简洁摄影棚背景，自然正面光照',
    'portrait': '生成自然写真，柔和光影与自然环境，保留真实皮肤纹理和人物特征',
    'avatar': '生成正面单人头像，简洁背景，脸部清晰，居中构图',
    'graduation': '生成学士服毕业纪念照，校园背景，学士帽与学士服结构准确',
}


def generate(image_path, instruction, params, provider, template=None):
    category = params.get('category') or (template.category if template else '')
    n = params.get('n', 1)
    if category == 'idphoto':
        spec = params.get('spec') or 'one_inch'
        if spec not in ID_SPECS:
            raise ValueError('证件照仅支持一寸、二寸或小二寸')
        quality = check_image(image_path)
        if not quality['passed']:
            raise ValueError('原始照片不适合证件照裁剪')
        cropped, _ = crop_image(image_path, spec, quality['faces'][0])
        cropped_path = save_output(cropped, 'id_crop')
        foreground_path = None
        paths = []
        try:
            web_path, mock = imaging.run_matting(cropped_path)
            if mock:
                raise ValueError('真实抠图服务尚未就绪，无法完成证件照底色合成')
            name = web_path.removeprefix('/files/outputs/')
            if not web_path.startswith('/files/outputs/') or Path(name).name != name:
                raise ValueError('抠图返回的图片路径无效')
            candidate = settings.OUTPUT_DIR / name
            if candidate.resolve().parent != settings.OUTPUT_DIR.resolve():
                raise ValueError('抠图返回的图片路径无效')
            foreground_path = candidate
            with Image.open(foreground_path) as fg:
                colors = list(BACKGROUNDS)
                start = colors.index(params.get('background', 'white'))
                for index in range(n):
                    image = compose_id(fg, spec, colors[(start + index) % 3])
                    if index >= 3:
                        image = adjust_image(image, 1.03, 1, 0)
                    paths.append(save_output(image, 'idphoto'))
            return paths, False
        except Exception:
            for path in paths:
                Path(path).unlink(missing_ok=True)
            raise
        finally:
            Path(cropped_path).unlink(missing_ok=True)
            if foreground_path:
                foreground_path.unlink(missing_ok=True)
    if category in SCENARIOS:
        instruction = SCENARIOS[category] + '；保持原人物身份、五官比例和年龄特征不变；' + instruction
    actual_params = dict(params)
    if template and template.image_path.startswith('/files/templates/'):
        name = template.image_path.removeprefix('/files/templates/')
        if Path(name).name != name:
            raise ValueError('模板参考图路径无效')
        actual_params['template_image'] = str(settings.TEMPLATE_DIR / name)
    if provider.name == 'local' and n > 1:
        paths = []
        for index in range(n):
            paths.extend(provider.edit_image(image_path, instruction + f'；构图方案{index + 1}',
                                             {**actual_params, 'n': 1}))
    else:
        paths = provider.edit_image(image_path, instruction, actual_params)
    if len(paths) != n:
        raise ValueError('生成引擎未返回要求数量的方案')
    if category == 'avatar':
        converted = []
        try:
            for path in paths:
                with Image.open(path) as image:
                    converted.append(save_output(ImageOps.fit(image, (512, 512),
                                                               Image.Resampling.LANCZOS), 'avatar'))
            return converted, bool(provider.mock_mode)
        except Exception:
            for path in converted:
                Path(path).unlink(missing_ok=True)
            raise
        finally:
            for path in paths:
                Path(path).unlink(missing_ok=True)
    return paths, bool(provider.mock_mode)
