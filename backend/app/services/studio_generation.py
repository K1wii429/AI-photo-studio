"""成员 C：证件照确定性合成与人物场景生成。"""

from pathlib import Path

from PIL import Image, ImageOps

from ..core.config import settings
from . import imaging
from .photo_tools import check_image, crop_image
from .studio_images import BACKGROUNDS, ID_SPECS, adjust_image, compose_id, save_output

SCENARIOS = {
    'professional': '生成自然真实的职业形象照，彻底替换原图背景与旧服装，穿剪裁得体的正式商务服装，现代办公或摄影棚高级背景，自然立体光照',
    'portrait': '生成自然真实的人像写真，彻底替换原图背景与旧服装，柔和自然光影与富有层次的环境氛围，保留真实皮肤纹理',
    'avatar': '生成富有生活感与氛围感的单人社交头像，避免纯白底证件照观感，彻底替换原图背景与旧服装，构图自然舒展',
    'graduation': '生成学士服毕业纪念照，彻底替换原图背景与旧服装，校园自然风景背景，学士帽与学士服结构准确',
    'children': '生成自然真实的儿童成长肖像，彻底替换原图背景与旧服装，使用适龄日常服装与温和光线；严格保留原儿童的年龄、五官、性别与儿童体态，不成人化、不添加成人妆容',
}

# 当用户已选择具体模板或填写了明确风格描述时，避免用僵硬的“简洁背景/正面光”覆盖模板和用户意图
SCENARIO_DIRECTED = {
    'professional': '生成自然真实的职业形象照，彻底替换原图纯色背景与旧服装',
    'portrait': '生成自然真实的人像写真，彻底替换原图背景与旧服装',
    'avatar': '生成富有生活感的单人社交头像，彻底替换原图纯色背景与旧服装，避免证件照观感',
    'graduation': '生成学士服毕业纪念照，学士帽与学士服结构准确，彻底替换原图背景与旧服装',
    'children': '生成自然真实的儿童成长肖像，彻底替换原图背景与旧服装；严格保留原儿童的年龄、五官、性别与儿童体态，不成人化、不添加成人妆容',
}

ID_OUTFITS = {
    'white_shirt': ('cn-idphoto-studio.webp', '干净平整的白色衬衫'),
    'dark_suit': ('cn-idphoto-white-suit-man.png', '深色商务西装与素色衬衫'),
}


def generate(image_path, instruction, params, provider, template=None):
    category = params.get('category') or (template.category if template else '')
    n = params.get('n', 1)
    if category == 'idphoto':
        spec = params.get('spec') or 'one_inch'
        if spec not in ID_SPECS:
            raise ValueError('证件照仅支持一寸、二寸或小二寸')
        outfit = params.get('outfit') or 'original'
        if outfit != 'original' and outfit not in ID_OUTFITS:
            raise ValueError('不支持的证件照服装')
        edited_path = None
        cropped_path = None
        foreground_path = None
        paths = []
        try:
            if outfit != 'original':
                if provider.name != 'cloud' or provider.mock_mode or not params.get('consent'):
                    raise ValueError('真实换装需要已授权的千问云端图像编辑服务')
                reference_name, garment = ID_OUTFITS[outfit]
                reference = settings.TEMPLATE_DIR / reference_name
                if not reference.is_file() or reference.resolve().parent != settings.TEMPLATE_DIR.resolve():
                    raise ValueError('证件照服装参考素材不可用')
                edited = provider.edit_image(
                    image_path,
                    '图1是唯一人物身份来源；只更换服装为' + garment
                    + '，不得更换脸、五官、脸型、年龄、肤色、发型和性别；'
                    '保持正面单人、头肩完整、自然表情、均匀光照，背景简洁；'
                    '图2只作为服装参考，不复制图2人物身份或面部。',
                    {'template_image': str(reference), 'consent': True, 'n': 1},
                )
                if len(edited) != 1:
                    raise ValueError('千问未返回一张有效换装照片')
                candidate = Path(edited[0]).resolve()
                if candidate.parent != settings.OUTPUT_DIR.resolve() or not candidate.is_file():
                    raise ValueError('千问返回的换装照片路径无效')
                edited_path = candidate
                image_path = str(candidate)
            quality = check_image(image_path)
            if not quality['passed']:
                raise ValueError('换装后照片未通过证件照质量检测' if edited_path else '原始照片不适合证件照裁剪')
            cropped, _ = crop_image(image_path, spec, quality['faces'][0])
            cropped_path = save_output(cropped, 'id_crop')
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
            if cropped_path:
                Path(cropped_path).unlink(missing_ok=True)
            if foreground_path:
                foreground_path.unlink(missing_ok=True)
            if edited_path:
                edited_path.unlink(missing_ok=True)
    if category in SCENARIOS:
        has_direction = bool(
            (template and template.prompt_hint) or (params.get('instruction') or '').strip()
        )
        prefix = SCENARIO_DIRECTED[category] if has_direction else SCENARIOS[category]
        instruction = prefix + '；严格保持原人物身份、五官比例、年龄与原有性别不变；' + instruction
    elif (params.get('instruction') or '').strip():
        instruction = (
            '彻底按描述重绘场景、服装与光影，严格保持原人物身份、五官比例、年龄与原有性别不变；'
            + instruction
        )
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
                    # 偏上 25% 构图裁为 1:1 头像，避免云端竖构图半身照被居中裁切头顶
                    converted.append(save_output(
                        ImageOps.fit(image, (512, 512), Image.Resampling.LANCZOS, centering=(0.5, 0.25)),
                        'avatar',
                    ))
            return converted, bool(provider.mock_mode)
        except Exception:
            for path in converted:
                Path(path).unlink(missing_ok=True)
            raise
        finally:
            for path in paths:
                Path(path).unlink(missing_ok=True)
    return paths, bool(provider.mock_mode)
