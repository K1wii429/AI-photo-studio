"""软件测试专题：quote_order_amount() 完整白盒覆盖测试 + 回归缺陷验证。"""

import io
from pathlib import Path

import pytest
from fastapi import HTTPException
from PIL import Image
from test_student1 import account, upload

from app.services import id_purpose, order_flow


# --------------------------------------------------------------------------- #
# 一、白盒测试：order_flow.quote_order_amount()
# 覆盖维度：语句覆盖(SC)、判定覆盖(DC)、条件覆盖(CC)、条件组合覆盖(MCC)、独立路径覆盖(PC)
# --------------------------------------------------------------------------- #
def test_whitebox_quote_order_amount_all_paths():
    # PC-01: 非法份数 quantity < 1 -> 立即抛 400
    with pytest.raises(HTTPException) as exc1:
        order_flow.quote_order_amount('idphoto', 'one_inch', quantity=0)
    assert exc1.value.status_code == 400 and '份数' in exc1.value.detail

    # PC-02: 负数单价覆盖 unit_price_override < 0 -> 立即抛 400
    with pytest.raises(HTTPException) as exc2:
        order_flow.quote_order_amount('idphoto', 'one_inch', quantity=1, unit_price_override=-5.0)
    assert exc2.value.status_code == 400 and '负数' in exc2.value.detail

    # PC-03: 默认类别定价 + 无多份折扣(qty<3) + 无优惠码（含 unit_price_override=0 回落默认价）
    r3 = order_flow.quote_order_amount('children', None, quantity=1, unit_price_override=0.0)
    assert r3['unit_price'] == 39.9
    assert r3['original_amount'] == 39.9
    assert r3['discount_amount'] == 0.0
    assert r3['final_amount'] == 39.9
    assert r3['discount_detail'] == ''

    # PC-04: 显式正数单价覆盖 + 多份 9 折(qty>=3) + 无优惠码
    r4 = order_flow.quote_order_amount('portrait', None, quantity=3, unit_price_override=50.0)
    assert r4['unit_price'] == 50.0
    assert r4['original_amount'] == 150.0
    assert r4['discount_amount'] == 15.0
    assert r4['final_amount'] == 135.0
    assert '9 折' in r4['discount_detail']

    # PC-05: 无效优惠码 -> 抛 400
    with pytest.raises(HTTPException) as exc5:
        order_flow.quote_order_amount('idphoto', 'one_inch', quantity=1, coupon_code='INVALID999')
    assert exc5.value.status_code == 400 and '无效' in exc5.value.detail

    # PC-06: 有效优惠码但原价未达满减门槛(background=9.9 < 15.0) -> 抛 400
    with pytest.raises(HTTPException) as exc6:
        order_flow.quote_order_amount('background', None, quantity=1, coupon_code='WELCOME10')
    assert exc6.value.status_code == 400 and '需订单满' in exc6.value.detail

    # PC-07: 满减型优惠码(type=="minus") + 无多份折扣（含大小写与首尾空格归一化）
    r7 = order_flow.quote_order_amount('idphoto', 'one_inch', quantity=1, coupon_code='  welcome10 ')
    assert r7['coupon_code'] == 'WELCOME10'
    assert r7['original_amount'] == 19.9
    assert r7['discount_amount'] == 5.0
    assert r7['final_amount'] == 14.9

    # PC-08: 折扣型优惠码(type=="percent") 未触顶（original=29.9, 85折省4.49 < 封顶20）
    r8 = order_flow.quote_order_amount('avatar', None, quantity=1, coupon_code='STUDIO85')
    assert r8['original_amount'] == 29.9
    assert r8['discount_amount'] == 4.49
    assert r8['final_amount'] == 25.41

    # PC-09: 多份 9 折 + 折扣型优惠码触顶(max_discount=20)叠加
    r9 = order_flow.quote_order_amount('graduation', 'portrait', quantity=3, coupon_code='STUDIO85')
    # unit=59.9+10=69.9, original=209.7, bulk=20.97, coupon=min(31.46, 20.0)=20.0, total=40.97
    assert r9['unit_price'] == 69.9
    assert r9['original_amount'] == 209.7
    assert r9['discount_amount'] == 40.97
    assert r9['final_amount'] == 168.73


# --------------------------------------------------------------------------- #
# 二、缺陷回归：防前端篡改金额、儿童照定价、1寸微信压图±2px容差与排版下载
# --------------------------------------------------------------------------- #
def test_order_enforces_server_pricing_and_preserves_bulk_discount(client):
    headers = account(client, 'audit-order-price')
    photo = upload(client, headers).json()
    styled = client.post(
        '/api/ai/style-transfer',
        headers=headers,
        json={'photo_id': photo['id'], 'style': 'film_warm', 'intensity': 0.5},
    ).json()
    work = client.post(
        '/api/works/local',
        headers=headers,
        json={'processed_id': styled['processed_id'], 'title': '防篡改测试作品'},
    ).json()

    # 即使前端试图传入 amount=0.01，服务端仍必须按真实价格表与 3 份 9 折计算
    order = client.post(
        '/api/orders',
        headers=headers,
        json={'work_id': work['id'], 'quantity': 3, 'amount': 0.01},
    )
    assert order.status_code == 200, order.text
    body = order.json()
    assert body['original_amount'] == round(29.9 * 3, 2)
    assert body['discount_amount'] == round(body['original_amount'] * 0.1, 2)
    assert body['amount'] == round(body['original_amount'] - body['discount_amount'], 2)


def test_wechat_one_inch_294x412_passes_general_one_inch_and_sheet_download(client, tmp_path):
    sample = Path(r'd:\软件工程\照片样本\微信图片_20261223195138_317_34.jpg')
    if not sample.is_file():
        pytest.skip('用户本地样本图不存在')

    # F43 用途校验：294×412 标准一寸微信压图应通过常规一寸照，但仍不通过小二寸护照规格(390×567)
    res_one = id_purpose.validate_photo_for_purpose(str(sample), 'general_one_inch')
    assert res_one['passed'] is True, res_one['checks']
    res_pass = id_purpose.validate_photo_for_purpose(str(sample), 'passport_visa')
    assert res_pass['passed'] is False

    # 排版下载对 294×412 标准一寸作品应放行
    headers = account(client, 'audit-sheet-294')
    up = client.post(
        '/api/photos/upload',
        headers=headers,
        data={'consent': 'true'},
        files={'file': ('id294.jpg', sample.read_bytes(), 'image/jpeg')},
    ).json()
    bf = client.post(
        '/api/ai/beautify',
        headers=headers,
        json={'photo_id': up['id'], 'smooth': 0},
    ).json()
    wk = client.post(
        '/api/works/local',
        headers=headers,
        json={'processed_id': bf['processed_id'], 'title': '一寸标准证件照'},
    ).json()
    upd = client.put(
        f"/api/works/{wk['id']}",
        headers=headers,
        json={'title': '一寸标准证件照', 'category': 'idphoto'},
    )
    assert upd.status_code == 200
    sheet = client.get(f"/api/works/{wk['id']}/download?variant=sheet", headers=headers)
    assert sheet.status_code == 200, sheet.text
    with Image.open(io.BytesIO(sheet.content)) as im:
        assert im.size[0] >= 1000 and im.size[1] >= 1000


def test_task_cancel_and_retry_and_support_feedback(client, monkeypatch):
    headers = account(client, 'cancel-feedback-user')
    photo = upload(client, headers).json()
    monkeypatch.setattr('app.api.ai.run_task', lambda task_id: None)

    created = client.post(
        '/api/tasks',
        headers=headers,
        json={'photo_id': photo['id'], 'route': 'local', 'params': {'category': 'portrait'}},
    )
    assert created.status_code == 200, created.text
    tid = created.json()['id']

    # 取消排队中的任务
    cancelled = client.post(f'/api/tasks/{tid}/cancel', headers=headers)
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()['status'] == 'cancelled'
    # 重复取消已取消任务应返回 400
    assert client.post(f'/api/tasks/{tid}/cancel', headers=headers).status_code == 400
    # 已取消任务允许重新发起重试
    retried = client.post(f'/api/tasks/{tid}/retry', headers=headers)
    assert retried.status_code == 200 and retried.json()['id'] != tid

    # 模拟客服与订单反馈：支持游客与登录态提交并即时生成模拟客服回复
    guest_fb = client.post(
        '/api/feedback',
        json={'category': 'order', 'content': '请问模拟支付会真实扣款吗？'},
    )
    assert guest_fb.status_code == 200, guest_fb.text
    assert guest_fb.json()['ticket_no'].startswith('FB')
    assert '模拟支付' in guest_fb.json()['reply']

    user_fb = client.post(
        '/api/feedback',
        headers=headers,
        json={'category': 'after_sale', 'order_no': 'ORD20261224001', 'content': '想咨询订单重做流程'},
    )
    assert user_fb.status_code == 200, user_fb.text
    assert user_fb.json()['order_no'] == 'ORD20261224001'

    fb_list = client.get('/api/feedback', headers=headers)
    assert fb_list.status_code == 200
    assert any(item['id'] == user_fb.json()['id'] for item in fb_list.json())

