"""覆盖本次补齐的全部功能：F10自定义背景/F12五官精修/F14发丝优化/F15服装替换/F16姿态优化/F21风格迁移/F29优惠计价/F43用途校验/F44局部修瑕/F45批量导出。"""

import io
import json
import zipfile

from PIL import Image
from test_student1 import FACE, account, upload

from app.core.config import settings
from app.services import imaging


def _fake_matting_output(path, *, hair_refine=False):
    out = settings.OUTPUT_DIR / 'goal_fg_test.png'
    with Image.open(path) as img:
        fg = img.convert('RGBA')
        # 制造真实半透明发丝边缘 + 透明背景角点
        px = fg.load()
        w, h = fg.size
        for y in range(h):
            for x in range(w):
                r, g, b, _ = px[x, y]
                if x < w // 5 or x > w * 4 // 5:
                    px[x, y] = (r, g, b, 0)
                elif x < w // 4 or x > w * 3 // 4:
                    px[x, y] = (r, g, b, 128)
                else:
                    px[x, y] = (r, g, b, 255)
        if hair_refine:
            fg = imaging.refine_hair_edges(fg)
        fg.save(out, 'PNG')
    return '/files/outputs/' + out.name, False


def test_f10_custom_background_upload_and_f14_hair_refine(client, monkeypatch):
    headers = account(client, 'goal-bg-user')
    photo = upload(client, headers).json()
    monkeypatch.setattr(imaging, 'rembg_available', lambda: False)

    # F14 发丝去溢色函数直接单元测试
    rgba = Image.new('RGBA', (120, 120), (20, 30, 40, 255))
    for x in range(30):
        for y in range(120):
            rgba.putpixel((x, y), (240, 240, 240, 90))
    refined = imaging.refine_hair_edges(rgba)
    assert refined.mode == 'RGBA' and refined.size == (120, 120)
    # 边缘原本的高亮底色残色应向主体深色靠拢
    assert refined.getpixel((25, 60))[0] < 240

    # F10 自定义背景上传接口校验（支持真实图片上传并注册为私有结果）
    bg_stream = io.BytesIO()
    Image.new('RGB', (400, 400), (45, 95, 160)).save(bg_stream, 'JPEG')
    res = client.post(
        '/api/ai/replace-background-custom',
        headers=headers,
        data={'photo_id': str(photo['id']), 'tone_match': '0.5', 'shadow': 'true', 'hair_refine': 'true'},
        files={'background_file': ('custom_bg.jpg', bg_stream.getvalue(), 'image/jpeg')},
    )
    assert res.status_code == 200, res.text
    payload = res.json()
    assert payload['image_path'].startswith('/files/outputs/')
    assert isinstance(payload['processed_id'], int)

    # 非图片背景文件应被拒绝
    bad = client.post(
        '/api/ai/replace-background-custom',
        headers=headers,
        data={'photo_id': str(photo['id'])},
        files={'background_file': ('bad.txt', b'not an image', 'text/plain')},
    )
    assert bad.status_code == 400


def test_f12_retouch_features_and_save_local_work(client):
    headers = account(client, 'goal-f12-user')
    photo = upload(client, headers).json()
    res = client.post(
        '/api/ai/retouch-features',
        headers=headers,
        json={
            'photo_id': photo['id'],
            'eye_enlarge': 35,
            'face_slim': 30,
            'eye_brighten': 40,
            'lip_enhance': 30,
            'nose_refine': 25,
        },
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data['mock'] is False
    assert data['applied']['eye_enlarge'] == 35
    assert data['applied']['lip_enhance'] == 30

    # 能保存为正式作品
    work = client.post(
        '/api/works/local',
        headers=headers,
        json={'processed_id': data['processed_id'], 'title': '五官精修测试'},
    )
    assert work.status_code == 200, work.text
    assert work.json()['image_path'] == data['image_path']


def test_f16_pose_optimize_and_f21_style_transfer_and_f44_blemish_heal(client):
    headers = account(client, 'goal-f16-user')
    photo = upload(client, headers).json()

    # F16 姿态智能优化
    pose = client.post(
        '/api/ai/pose-optimize',
        headers=headers,
        json={'photo_id': photo['id'], 'auto_level': True, 'center_face': True},
    )
    assert pose.status_code == 200, pose.text
    pose_data = pose.json()
    assert pose_data['mock'] is False
    assert -15.0 <= pose_data['applied_angle'] <= 15.0

    # F21 本地保身份风格迁移预设与渲染
    styles = client.get('/api/ai/styles').json()
    assert len(styles) == 6
    styled = client.post(
        '/api/ai/style-transfer',
        headers=headers,
        json={'photo_id': photo['id'], 'style': 'new_chinese', 'intensity': 0.8},
    )
    assert styled.status_code == 200, styled.text
    assert styled.json()['style'] == 'new_chinese'

    # F44 局部修瑕
    healed = client.post(
        '/api/ai/blemish-heal',
        headers=headers,
        json={
            'photo_id': photo['id'],
            'spots': [{'x': 0.48, 'y': 0.42, 'radius': 0.02}, {'x': 0.52, 'y': 0.55, 'radius': 0.015}],
        },
    )
    assert healed.status_code == 200, healed.text
    assert healed.json()['spot_count'] == 2

    # 局部修瑕结果也可保存为作品
    saved = client.post(
        '/api/works/local',
        headers=headers,
        json={'processed_id': healed.json()['processed_id'], 'title': '局部修瑕版本'},
    )
    assert saved.status_code == 200, saved.text


def test_f15_outfit_replace_endpoint_creates_task(client, monkeypatch):
    headers = account(client, 'goal-f15-user')
    photo = upload(client, headers).json()
    presets = client.get('/api/ai/outfits').json()
    assert any(p['key'] == 'business_suit' for p in presets)

    monkeypatch.setattr('app.api.ai.run_task', lambda task_id: None)
    task = client.post(
        '/api/ai/outfit-replace',
        headers=headers,
        json={'photo_id': photo['id'], 'outfit_preset': 'business_suit', 'route': 'local', 'n': 2},
    )
    assert task.status_code == 200, task.text
    body = task.json()
    assert body['params']['category'] == 'professional'
    assert '深色商务西装' in body['params']['instruction']
    assert body['params']['n'] == 2


def test_f43_purpose_validation_and_f45_batch_export(client, monkeypatch):
    headers = account(client, 'goal-f43-user')
    photo = upload(client, headers).json()

    rules = client.get('/api/photos/purpose-rules').json()
    assert len(rules) >= 5
    checked = client.post(
        '/api/photos/validate-purpose',
        headers=headers,
        json={'photo_id': photo['id'], 'purpose': 'passport_visa'},
    )
    assert checked.status_code == 200, checked.text
    report = checked.json()
    assert report['purpose'] == 'passport_visa'
    assert len(report['checks']) == 5
    assert '不代表官方' in report['disclaimer']

    # F45 批量多规格与多纸张排版导出 ZIP
    monkeypatch.setattr(imaging, 'run_matting', _fake_matting_output)
    exported = client.post(
        '/api/photos/batch-export',
        headers=headers,
        json={
            'photo_id': photo['id'],
            'specs': ['one_inch', 'two_inch'],
            'backgrounds': ['white', 'blue'],
            'sheets': ['five_inch', 'six_inch'],
            'hair_refine': True,
        },
    )
    assert exported.status_code == 200, exported.text
    assert exported.headers['content-type'] == 'application/zip'
    with zipfile.ZipFile(io.BytesIO(exported.content)) as zf:
        names = set(zf.namelist())
        assert 'manifest.json' in names
        assert 'singles/one_inch_white.jpg' in names
        assert 'singles/two_inch_blue.jpg' in names
        assert 'sheets/one_inch_white_five_inch.jpg' in names
        assert 'sheets/two_inch_blue_six_inch.jpg' in names
        manifest = json.loads(zf.read('manifest.json').decode('utf-8'))
        # 2 specs * 2 bgs = 4 singles + 4 * 2 sheets = 8 sheets => 12 total
        assert manifest['count'] == 12


def test_f29_coupon_quote_and_discounted_order(client):
    headers = account(client, 'goal-f29-user')
    photo = upload(client, headers).json()
    # 通过 F21 风格迁移快速生成一个真实作品
    styled = client.post(
        '/api/ai/style-transfer',
        headers=headers,
        json={'photo_id': photo['id'], 'style': 'film_warm', 'intensity': 0.6},
    ).json()
    work = client.post(
        '/api/works/local',
        headers=headers,
        json={'processed_id': styled['processed_id'], 'title': '胶片作品'},
    ).json()

    coupons = client.get('/api/orders/coupons').json()
    assert any(c['code'] == 'WELCOME10' for c in coupons)

    # 3 份起享 9 折 + 优惠码 WELCOME10 满 15 减 5
    quote = client.post(
        '/api/orders/quote',
        headers=headers,
        json={'work_id': work['id'], 'quantity': 3, 'coupon_code': 'WELCOME10'},
    )
    assert quote.status_code == 200, quote.text
    q = quote.json()
    assert q['original_amount'] == round(q['unit_price'] * 3, 2)
    assert q['discount_amount'] > 5.0
    assert q['final_amount'] == round(q['original_amount'] - q['discount_amount'], 2)

    # 下单携带优惠码，落库原价/优惠/实付
    order = client.post(
        '/api/orders',
        headers=headers,
        json={'work_id': work['id'], 'quantity': 3, 'coupon_code': 'WELCOME10'},
    )
    assert order.status_code == 200, order.text
    od = order.json()
    assert od['coupon_code'] == 'WELCOME10'
    assert od['original_amount'] == q['original_amount']
    assert od['discount_amount'] == q['discount_amount']
    assert od['amount'] == q['final_amount']

    # 无效优惠码应拒绝
    bad_coupon = client.post(
        '/api/orders/quote',
        headers=headers,
        json={'work_id': work['id'], 'quantity': 1, 'coupon_code': 'NO_SUCH_CODE'},
    )
    assert bad_coupon.status_code == 400
    assert FACE.is_file()
