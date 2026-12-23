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


def test_avatar_and_template_prompts_avoid_idphoto_lockin_and_preserve_gender(client, monkeypatch):
    from pathlib import Path

    from app.core.database import SessionLocal
    from app.models import Template
    from app.providers.dashscope import DashScopeProvider
    from app.providers.local_diffusion import _to_diffusion_prompt

    # 1. 所有在售创意模板应有独特且具体的场景 prompt_hint，不再共用空泛通配句
    manifest = json.loads(
        (Path(__file__).parents[1] / 'template_manifest.json').read_text(encoding='utf-8')
    )
    creative_active = [
        e for e in manifest if not e.get('retired') and e.get('category') != 'idphoto'
    ]
    hints = [e['prompt_hint'] for e in creative_active]
    assert len(hints) == len(set(hints)), '创意模板存在重复空泛的 prompt_hint'

    # 2. 头像 + 咖啡暖光模板不再拼接会锁死白底的“简洁背景”，并明确要求替换原背景/服装且保性别
    headers = account(client, 'prompt-audit-user')
    photo = upload(client, headers).json()
    with SessionLocal() as db:
        tpl = Template(
            name='日常头像 · 咖啡暖光',
            category='avatar',
            image_path='/files/templates/cn-avatar-cafe-man.png',
            prompt_hint='温暖木质咖啡馆内生活感半身社交头像，彻底替换原纯色背景与旧服装，换穿橄榄绿色亚麻休闲衬衫',
            active=True,
        )
        db.add(tpl)
        db.commit()
        tpl_id = tpl.id

    captured = []

    def fake_edit(self, path, instruction, params=None):
        captured.append((instruction, params))
        out = settings.OUTPUT_DIR / 'prompt_audit_avatar.png'
        # 模拟竖构图半身图，验证偏上裁切不会把顶部裁丢
        img = Image.new('RGB', (600, 900), (30, 40, 50))
        for y in range(250):
            for x in range(600):
                img.putpixel((x, y), (240, 200, 120))
        img.save(out)
        return [str(out)]

    monkeypatch.setattr(DashScopeProvider, 'edit_image', fake_edit)
    res = client.post(
        '/api/tasks',
        headers=headers,
        json={'photo_id': photo['id'], 'route': 'cloud', 'template_id': tpl_id, 'params': {'category': 'avatar'}},
    )
    assert res.status_code == 200, res.text
    task = client.get(f"/api/tasks/{res.json()['id']}", headers=headers).json()
    assert task['status'] == 'done'
    sent_instruction = captured[0][0]
    assert '简洁背景' not in sent_instruction
    assert '替换原图纯色背景' in sent_instruction
    assert '原有性别' in sent_instruction
    assert '咖啡馆' in sent_instruction
    # 验证头像偏上 25% 裁剪保留顶部暖色头顶区域而非正中心裁剪
    out_file = settings.OUTPUT_DIR / task['results'][0].split('/')[-1]
    with Image.open(out_file) as avatar_im:
        assert avatar_im.size == (512, 512)
        assert avatar_im.getpixel((256, 10))[0] > 180

    # 3. 本地 SD-Turbo 中文指令自动映射为英文摄影提示词
    en_prompt = _to_diffusion_prompt('温暖木质咖啡馆内，橄榄绿休闲衬衫，咖啡暖光头像', {'category': 'avatar'})
    assert 'cafe' in en_prompt.lower() and 'warm' in en_prompt.lower()


def test_realtime_local_preview_and_zero_color_shift_retouch(client, monkeypatch):
    import cv2
    import numpy as np
    from PIL import ImageCms

    from app.core.database import SessionLocal
    from app.models import Photo
    from app.services import portrait_enhance
    from app.services.photo_tools import decode_image

    headers = account(client, 'goal-preview-user')
    photo = upload(client, headers).json()
    monkeypatch.setattr(imaging, 'rembg_available', lambda: False)

    with SessionLocal() as db:
        before_count = db.query(Photo).count()

    # 1. 七种本地模式均支持实时预览接口且不产生额外落库记录
    cases = [
        ('beautify', {'smooth': 4, 'whiten': 2, 'warmth': 10}),
        ('retouch', {'eye_enlarge': 25, 'face_slim': 20, 'eye_brighten': 30, 'lip_enhance': 15, 'nose_refine': 10}),
        ('heal', {'spots': [{'x': 0.5, 'y': 0.45, 'radius': 0.02}]}),
        ('pose', {'auto_level': True, 'center_face': True}),
        ('style', {'style': 'film_warm', 'intensity': 0.7}),
        ('matting', {'hair_refine': True}),
        ('background', {'color': 'blue', 'tone_match': 0.6, 'shadow': True, 'hair_refine': True}),
    ]
    for mode_name, params in cases:
        res = client.post(
            '/api/ai/preview-local',
            headers=headers,
            json={'photo_id': photo['id'], 'mode': mode_name, 'params': params},
        )
        assert res.status_code == 200, (mode_name, res.text)
        expected_mime = 'image/png' if mode_name == 'matting' else 'image/jpeg'
        assert res.headers['content-type'].startswith(expected_mime)
        with Image.open(io.BytesIO(res.content)) as preview_img:
            assert min(preview_img.size) >= 64

    # 2. 自定义背景实时预览不落库
    bg_buf = io.BytesIO()
    Image.new('RGB', (320, 320), (32, 74, 128)).save(bg_buf, 'JPEG')
    custom_res = client.post(
        '/api/ai/preview-background-custom',
        headers=headers,
        data={'photo_id': str(photo['id']), 'tone_match': '0.5', 'shadow': 'true', 'hair_refine': 'true'},
        files={'background_file': ('bg.jpg', bg_buf.getvalue(), 'image/jpeg')},
    )
    assert custom_res.status_code == 200, custom_res.text
    assert custom_res.headers['content-type'].startswith('image/jpeg')

    with SessionLocal() as db:
        assert db.query(Photo).count() == before_count

    # 3. 五官精修全零参数严格无像素偏移；仅亮眼不导致整脸偏色
    src_rgb = np.array(Image.open(FACE).convert('RGB'))
    lm_report = portrait_enhance.inspect_landmarks(src_rgb)
    pts = np.asarray([(p['x'], p['y']) for p in lm_report['landmarks']], dtype=np.float32)
    zero_img, _ = portrait_enhance.render_retouch_features_array(
        src_rgb, pts, eye_enlarge=0, face_slim=0, eye_brighten=0, lip_enhance=0, nose_refine=0
    )
    assert np.array_equal(src_rgb, np.asarray(zero_img))

    eye_img, _ = portrait_enhance.render_retouch_features_array(
        src_rgb, pts, eye_enlarge=0, face_slim=0, eye_brighten=60, lip_enhance=0, nose_refine=0
    )
    lab_src = cv2.cvtColor(src_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    lab_eye = cv2.cvtColor(np.asarray(eye_img), cv2.COLOR_RGB2LAB).astype(np.float32)
    # 眼周提亮仅调节眼部蒙版内的亮度通道，整图 a/b 通道色差应几乎为零
    mean_ab_diff = float(np.mean(np.abs(lab_eye[..., 1:] - lab_src[..., 1:])))
    assert mean_ab_diff < 0.2, f'Unexpected chroma shift: {mean_ab_diff}'

    # 4. decode_image 对含 ICC 配置文件的图片自动转换至 sRGB 而不报错
    icc_bytes = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
    icc_stream = io.BytesIO()
    Image.new('RGB', (200, 200), (196, 152, 130)).save(icc_stream, 'JPEG', icc_profile=icc_bytes)
    decoded = decode_image(icc_stream.getvalue())
    assert decoded.mode == 'RGB' and decoded.size == (200, 200)


def test_mediapipe_primary_and_creative_vs_strict_quality_modes(client, monkeypatch):
    from app.services import photo_tools

    # 1. MediaPipe 为主检测器：即使旧版 OpenCV Haar 在复杂背景误检出第二个“幽灵人脸”，也不误杀正常单人照
    class _FakeNoisyCascade:
        def detectMultiScale(self, *args, **kwargs):
            return [[10, 10, 80, 80], [200, 200, 90, 90]]

    monkeypatch.setattr(photo_tools, 'detector', lambda: _FakeNoisyCascade())
    with Image.open(FACE) as face_img:
        strict_res = photo_tools.inspect_image(face_img, mode='strict')
        assert strict_res['passed'] is True
        assert strict_res['face_count'] == 1
        assert not any('不一致' in issue for issue in strict_res['issues'])

        # 2. 轻微歪头（18°）：证件照 strict 模式拒绝，创意工作台 creative 模式通过并给非阻断提示
        tilted = face_img.rotate(18, Image.Resampling.BICUBIC)
        assert photo_tools.inspect_image(tilted, mode='strict')['passed'] is False
        creative_tilted = photo_tools.inspect_image(tilted, mode='creative')
        assert creative_tilted['passed'] is True
        assert any('角度' in w or '侧头' in w for w in creative_tilted['warnings'])

        # 3. 创意模式接口与任务入口协同校验
        headers = account(client, 'creative-quality-user')
        buf = io.BytesIO()
        tilted.convert('RGB').save(buf, 'JPEG', quality=92)
        up = client.post(
            '/api/photos/upload',
            headers=headers,
            data={'consent': 'true'},
            files={'file': ('tilted.jpg', buf.getvalue(), 'image/jpeg')},
        ).json()
        assert client.post('/api/ai/check', headers=headers, json={'photo_id': up['id'], 'mode': 'strict'}).json()['passed'] is False
        assert client.post('/api/ai/check', headers=headers, json={'photo_id': up['id'], 'mode': 'creative'}).json()['passed'] is True
        # 证件照任务保持严格拦截，普通人像任务按宽松模式放行
        assert client.post(
            '/api/tasks',
            headers=headers,
            json={'photo_id': up['id'], 'route': 'local', 'params': {'category': 'idphoto'}},
        ).status_code == 400
        monkeypatch.setattr('app.api.ai.run_task', lambda task_id: None)
        assert client.post(
            '/api/tasks',
            headers=headers,
            json={'photo_id': up['id'], 'route': 'local', 'params': {'category': 'portrait'}},
        ).status_code == 200



