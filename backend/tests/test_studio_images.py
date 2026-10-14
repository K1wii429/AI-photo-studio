import importlib.util

import pytest
from PIL import Image, ImageChops


def service():
    assert importlib.util.find_spec('app.services.studio_images'), '成员 C 图像服务尚未实现'
    from app.services import studio_images
    return studio_images


@pytest.mark.parametrize('spec,size', [('one_inch', (295, 413)),
                                      ('two_inch', (413, 579)),
                                      ('small_two_inch', (390, 567))])
def test_id_spec_and_alpha_composition(spec, size):
    module = service()
    fg = Image.new('RGBA', size, (255, 0, 0, 0))
    fg.putpixel((10, 10), (255, 0, 0, 128))
    result = module.compose_id(fg, spec, 'blue')
    assert result.size == size
    assert result.getpixel((0, 0)) == (67, 142, 219)
    red, green, blue = result.getpixel((10, 10))
    assert 155 <= red <= 165 and 65 <= green <= 75 and 100 <= blue <= 115


def test_id_refuses_fake_matting_and_unknown_background():
    module = service()
    with pytest.raises(ValueError):
        module.compose_id(Image.new('RGB', (400, 600)), 'one_inch', 'white')
    with pytest.raises(ValueError):
        module.compose_id(Image.new('RGBA', (400, 600)), 'one_inch', 'orange')


def test_id_refuses_empty_foreground_instead_of_blank_id_photo():
    with pytest.raises(ValueError, match='前景'):
        service().compose_id(Image.new('RGBA', (295, 413), (90, 80, 70, 0)),
                             'one_inch', 'white')


def test_sheet_retains_photo_pixels_and_fits_margins():
    module = service()
    photo = Image.new('RGB', (295, 413), (13, 35, 79))
    sheet = module.print_sheet(photo)
    assert sheet.size == (1795, 1205)
    import numpy as np
    pixels = np.array(sheet)
    assert np.all(pixels == (13, 35, 79), axis=2).sum() == 10 * 295 * 413
    assert sheet.getpixel((0, 0)) == (255, 255, 255)


def test_edit_does_not_mutate_source_and_changes_pixels():
    module = service()
    source = Image.new('RGB', (80, 80), (100, 120, 140))
    source.putpixel((40, 40), (125, 145, 165))
    before = source.tobytes()
    adjusted = module.adjust_image(source, 1.3, 1.2, 0.5)
    assert adjusted.size == source.size
    assert source.tobytes() == before
    assert ImageChops.difference(source, adjusted).getbbox()
    neutral = module.adjust_image(source, 1, 1, 0)
    assert neutral.tobytes() == before
    beauty = module.adjust_image(source, 1, 1, 1)
    assert beauty.tobytes() != before


def test_edit_rejects_out_of_range():
    module = service()
    for params in [(3, 1, 0), (1, -1, 0), (1, 1, 2)]:
        with pytest.raises(ValueError):
            module.adjust_image(Image.new('RGB', (80, 80)), *params)


def test_share_watermark_and_save_dpi(tmp_path):
    module = service()
    source = Image.new('RGB', (1800, 2000), 'white')
    shared = module.share_image(source)
    assert max(shared.size) <= 1200
    assert ImageChops.difference(shared, Image.new('RGB', shared.size, 'white')).getbbox()
    path = module.save_output(shared, directory=tmp_path)
    with Image.open(path) as loaded:
        assert loaded.info['dpi'] == (300, 300)
        assert loaded.size == shared.size
