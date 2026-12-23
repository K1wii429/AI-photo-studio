"""成员D：F28 订单 / F29 支付 / F30 交付 / F31 权限 / F32 模板 / F33 售后 / F34 审核 / F35 统计 / F36 日志。

验收口径对照《AI照相馆项目四人功能分工任务表》里刘卓然（成员D）的 9 项功能。
外部支付通道未接入，F29 走 `channel=mock` 模拟支付，断言里已体现模拟方式。
"""
import io
from uuid import uuid4

from PIL import Image

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import Photo, Task, User, Work


def account(client, name, role="user"):
    """注册账号并强制指定角色。

    后端约定"第一个注册的用户自动成为管理员"，这里统一纠正成测试需要的角色；
    角色写在 JWT 里，所以改完角色要重新登录才生效。
    """
    registered = client.post(
        "/api/auth/register", json={"username": name, "password": "secret123"}
    )
    assert registered.status_code == 200, registered.text
    with SessionLocal() as db:
        user = db.query(User).filter_by(username=name).one()
        user.role = role
        db.commit()
    token = client.post(
        "/api/auth/login", data={"username": name, "password": "secret123"}
    ).json()
    return {"Authorization": f"Bearer {token['access_token']}"}


def make_work(username, title="证件照作品", category="idphoto"):
    """直接落库造一个作品，等价于成员C 保存作品之后的状态。"""
    with SessionLocal() as db:
        user = db.query(User).filter_by(username=username).one()
        name = f"d-work-{uuid4().hex}.jpg"
        Image.new("RGB", (295, 413), "white").save(settings.OUTPUT_DIR / name, "JPEG")
        work = Work(
            user_id=user.id,
            title=title,
            image_path=f"/files/outputs/{name}",
            source_path=f"/files/outputs/{name}",
            category=category,
        )
        db.add(work)
        db.commit()
        return work.id


def place_order(client, headers, work_id, **extra):
    response = client.post("/api/orders", headers=headers, json={"work_id": work_id, **extra})
    assert response.status_code == 200, response.text
    return response.json()


def paid_order(client, headers, username, **extra):
    """下单 + 模拟支付成功，返回最新的订单详情。"""
    order = place_order(client, headers, make_work(username), **extra)
    payment = client.post(f"/api/orders/{order['id']}/pay", headers=headers, json={})
    assert payment.status_code == 200, payment.text
    detail = client.get(f"/api/orders/{order['id']}", headers=headers)
    assert detail.status_code == 200
    return detail.json()


def order_detail(client, headers, order_id):
    response = client.get(f"/api/orders/{order_id}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


# ------------------------------------------------------------------ F28 订单管理


def test_order_records_item_spec_amount_and_delivery_fields(client):
    headers = account(client, "buyer")
    work_id = make_work("buyer")
    order = place_order(
        client,
        headers,
        work_id,
        spec={"spec": "two_inch", "background": "blue"},
        contact="13800000000",
        remark="急件",
    )
    assert order["status"] == "pending" and order["status_label"] == "待支付"
    assert order["order_no"].startswith("LS")
    assert order["item_name"] == "证件照精修"
    assert order["quantity"] == 1
    # 证件照基础价 19.9 + 2寸加价 5.0
    assert order["unit_price"] == 24.9 and order["amount"] == 24.9
    assert order["spec"]["background"] == "blue" and order["spec"]["category"] == "idphoto"
    assert order["contact"] == "13800000000" and order["remark"] == "急件"
    # 交付相关字段下单时为空，且此时不可支付以外的操作
    assert order["delivery_path"] == "" and order["delivered_at"] is None
    assert order["download_count"] == 0
    assert order["can_pay"] and order["can_cancel"]
    assert not order["can_deliver"] and not order["can_download"] and not order["can_after_sale"]


def test_order_quantity_overrides_amount_and_lists_by_status(client):
    headers = account(client, "buyer")
    work_id = make_work("buyer")
    order = place_order(client, headers, work_id, quantity=2)
    assert order["amount"] == 39.8 and order["quantity"] == 2

    assert len(client.get("/api/orders", headers=headers).json()) == 1
    assert client.get("/api/orders?status=paid", headers=headers).json() == []
    assert len(client.get("/api/orders?status=pending", headers=headers).json()) == 1

    cancelled = client.post(f"/api/orders/{order['id']}/cancel", headers=headers)
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
    assert client.get("/api/orders?status=cancelled", headers=headers).json()[0]["id"] == order["id"]
    # 终态不能再取消
    assert client.post(f"/api/orders/{order['id']}/cancel", headers=headers).status_code == 400


def test_order_isolated_between_users(client):
    buyer = account(client, "buyer")
    other = account(client, "other")
    work_id = make_work("buyer")
    order = place_order(client, buyer, work_id)

    assert client.post("/api/orders", headers=other, json={"work_id": work_id}).status_code == 404
    assert client.get(f"/api/orders/{order['id']}", headers=other).status_code == 404
    assert client.get("/api/orders", headers=other).json() == []


def test_order_state_machine_rejects_illegal_transitions(client):
    buyer = account(client, "buyer")
    staff = account(client, "staff", "staff")
    order = place_order(client, buyer, make_work("buyer"))

    # 未支付不能交付、不能发起售后
    assert client.post(f"/api/orders/{order['id']}/deliver", headers=buyer).status_code == 400
    assert (
        client.post(
            f"/api/orders/{order['id']}/after-sales",
            headers=buyer,
            json={"type": "refund", "reason": "不想要了"},
        ).status_code
        == 400
    )
    # 后台也不能从待支付直接跳到已交付
    skipped = client.post(
        f"/api/admin/orders/{order['id']}/status", headers=staff, json={"status": "delivered"}
    )
    assert skipped.status_code == 400 and "不能从" in skipped.json()["detail"]

    # 合法路径：待支付 → 已支付 → 制作中 → 已交付
    client.post(f"/api/orders/{order['id']}/pay", headers=buyer, json={})
    for target in ("producing", "delivered"):
        moved = client.post(
            f"/api/admin/orders/{order['id']}/status", headers=staff, json={"status": target}
        )
        assert moved.status_code == 200 and moved.json()["status"] == target


# ------------------------------------------------------------------ F29 在线支付


def test_payment_failure_and_unknown_are_queryable_then_succeed(client):
    headers = account(client, "buyer")
    order = place_order(client, headers, make_work("buyer"))

    failed = client.post(
        f"/api/orders/{order['id']}/pay", headers=headers, json={"outcome": "failed"}
    ).json()
    assert failed["status"] == "failed" and failed["status_label"] == "支付失败"
    assert failed["fail_reason"]
    assert order_detail(client, headers, order["id"])["status"] == "pending"

    unknown = client.post(
        f"/api/orders/{order['id']}/pay", headers=headers, json={"outcome": "unknown"}
    ).json()
    assert unknown["status"] == "unknown" and unknown["status_label"] == "待确认"
    assert unknown["can_confirm"] is True

    pending = client.get("/api/payments?status=unknown", headers=headers).json()
    assert [item["payment_no"] for item in pending] == [unknown["payment_no"]]
    single = client.get(f"/api/payments/{unknown['id']}", headers=headers)
    assert single.status_code == 200 and single.json()["order_no"] == order["order_no"]

    paid = client.post(f"/api/orders/{order['id']}/pay", headers=headers, json={}).json()
    assert paid["status"] == "success" and paid["trade_no"].startswith("MOCK")
    detail = order_detail(client, headers, order["id"])
    assert detail["status"] == "paid" and detail["status_label"] == "已支付"
    assert len(detail["payments"]) == 3 and detail["can_download"]

    # 已支付订单不能重复支付
    again = client.post(f"/api/orders/{order['id']}/pay", headers=headers, json={})
    assert again.status_code == 400 and "不可支付" in again.json()["detail"]


def test_alipay_sandbox_channel_is_reserved_not_enabled(client):
    headers = account(client, "buyer")
    order = place_order(client, headers, make_work("buyer"))
    response = client.post(
        f"/api/orders/{order['id']}/pay", headers=headers, json={"channel": "alipay_sandbox"}
    )
    assert response.status_code == 503 and "沙箱" in response.json()["detail"]


def test_staff_confirms_unknown_payment_during_reconciliation(client):
    buyer = account(client, "buyer")
    staff = account(client, "staff", "staff")
    order = place_order(client, buyer, make_work("buyer"))
    unknown = client.post(
        f"/api/orders/{order['id']}/pay", headers=buyer, json={"outcome": "unknown"}
    ).json()

    queue = client.get("/api/admin/payments?needs_confirm=true", headers=staff).json()
    assert queue["total"] == 1 and queue["items"][0]["id"] == unknown["id"]

    # 普通用户无权对账
    assert (
        client.post(
            f"/api/admin/payments/{unknown['id']}/confirm", headers=buyer, json={}
        ).status_code
        == 403
    )

    confirmed = client.post(
        f"/api/admin/payments/{unknown['id']}/confirm",
        headers=staff,
        json={"status": "success", "note": "柜台核实到账"},
    )
    assert confirmed.status_code == 200 and confirmed.json()["status"] == "success"
    assert order_detail(client, buyer, order["id"])["status"] == "paid"

    # 已确认的流水不能重复确认
    assert (
        client.post(
            f"/api/admin/payments/{unknown['id']}/confirm", headers=staff, json={}
        ).status_code
        == 400
    )


# ------------------------------------------------------------------ F30 电子交付


def test_delivery_after_payment_and_repeat_download_from_history(client):
    headers = account(client, "buyer")
    order = paid_order(client, headers, "buyer")

    info = client.get(f"/api/orders/{order['id']}/delivery", headers=headers).json()
    assert info["available"] is True and info["reason"] == ""
    assert info["download_url"] == f"/api/orders/{order['id']}/download"
    assert info["work_title"] == "证件照作品"

    first = client.get(f"/api/orders/{order['id']}/download", headers=headers)
    assert first.status_code == 200 and first.headers["content-type"] == "image/jpeg"
    assert client.get(f"/api/orders/{order['id']}/download", headers=headers).status_code == 200

    delivered = client.post(f"/api/orders/{order['id']}/deliver", headers=headers).json()
    assert delivered["status"] == "delivered" and delivered["delivered_at"]
    # 已交付后仍可从订单历史再次下载
    assert client.get(f"/api/orders/{order['id']}/download", headers=headers).status_code == 200
    detail = order_detail(client, headers, order["id"])
    assert detail["download_count"] == 3 and detail["last_download_at"]


def test_unpaid_order_cannot_be_delivered_or_downloaded(client):
    headers = account(client, "buyer")
    order = place_order(client, headers, make_work("buyer"))

    info = client.get(f"/api/orders/{order['id']}/delivery", headers=headers).json()
    assert info["available"] is False and "尚未支付" in info["reason"]
    assert info["download_url"] == ""
    assert client.get(f"/api/orders/{order['id']}/download", headers=headers).status_code == 400
    assert client.post(f"/api/orders/{order['id']}/deliver", headers=headers).status_code == 400


# ------------------------------------------------------------------ F31 用户与权限


def test_rbac_matrix_for_user_staff_and_admin(client):
    user = account(client, "plain")
    staff = account(client, "staff", "staff")
    admin = account(client, "boss", "admin")

    assert client.get("/api/users/me", headers=user).status_code == 200

    # 普通用户完全进不了后台
    for path in ("/api/admin/users", "/api/admin/orders", "/api/admin/stats", "/api/admin/logs"):
        assert client.get(path, headers=user).status_code == 403, path

    # 工作人员可处理订单/售后/审核，但不能管用户、模板与统计
    assert client.get("/api/admin/orders", headers=staff).status_code == 200
    assert client.get("/api/admin/after-sales", headers=staff).status_code == 200
    assert client.get("/api/admin/works", headers=staff).status_code == 200
    assert client.get("/api/admin/users", headers=staff).status_code == 403
    assert client.get("/api/admin/templates", headers=staff).status_code == 403
    assert client.get("/api/admin/stats", headers=staff).status_code == 403

    # 管理员全通
    assert client.get("/api/admin/users", headers=admin).status_code == 200
    assert client.get("/api/admin/templates", headers=admin).status_code == 200
    assert client.get("/api/admin/stats", headers=admin).status_code == 200
    assert client.get("/api/admin/logs", headers=admin).status_code == 200

    # 未登录一律 401
    assert client.get("/api/admin/users").status_code == 401


def test_admin_changes_role_and_disabled_account_loses_access(client):
    plain = account(client, "plain")
    admin = account(client, "boss", "admin")
    with SessionLocal() as db:
        target_id = db.query(User).filter_by(username="plain").one().id

    listed = client.get("/api/admin/users", headers=admin).json()
    assert listed["total"] == 2
    row = next(item for item in listed["items"] if item["id"] == target_id)
    assert row["role_label"] == "普通用户" and row["active"] is True

    promoted = client.patch(
        f"/api/admin/users/{target_id}", headers=admin, json={"role": "staff"}
    )
    assert promoted.status_code == 200 and promoted.json()["role"] == "staff"

    disabled = client.patch(
        f"/api/admin/users/{target_id}", headers=admin, json={"active": False}
    )
    assert disabled.status_code == 200 and disabled.json()["active"] is False
    # 停用后不能登录，已签发的 token 也立即失效
    assert (
        client.post(
            "/api/auth/login", data={"username": "plain", "password": "secret123"}
        ).status_code
        == 403
    )
    assert client.get("/api/users/me", headers=plain).status_code == 403

    assert client.get("/api/admin/users?active=false", headers=admin).json()["total"] == 1


def test_admin_cannot_demote_or_disable_itself(client):
    admin = account(client, "boss", "admin")
    with SessionLocal() as db:
        me = db.query(User).filter_by(username="boss").one().id
    assert (
        client.patch(f"/api/admin/users/{me}", headers=admin, json={"role": "user"}).status_code
        == 409
    )
    assert (
        client.patch(f"/api/admin/users/{me}", headers=admin, json={"active": False}).status_code
        == 409
    )
    missing = client.patch("/api/admin/users/999999", headers=admin, json={"active": False})
    assert missing.status_code == 404


# ------------------------------------------------------------------ F32 模板与内容管理


def test_template_create_edit_toggle_and_delete(client):
    admin = account(client, "boss", "admin")
    user = account(client, "plain")

    created = client.post(
        "/api/admin/templates",
        headers=admin,
        json={
            "name": "学士服毕业照",
            "category": "graduation",
            "prompt_hint": "深蓝学士服",
            "sort_order": 5,
        },
    )
    assert created.status_code == 200, created.text
    template = created.json()
    assert template["active"] is True and template["is_background"] is False
    assert template["created_at"]

    # 上架后公共模板接口可见（未登录也可浏览）
    public = client.get("/api/templates?category=graduation").json()
    assert [item["id"] for item in public] == [template["id"]]
    assert client.get("/api/templates?category=idphoto").json() == []

    edited = client.patch(
        f"/api/admin/templates/{template['id']}",
        headers=admin,
        json={"description": "深蓝学士服 · 可换背景", "is_background": True, "active": True},
    )
    assert edited.status_code == 200
    assert edited.json()["description"] == "深蓝学士服 · 可换背景"
    assert edited.json()["is_background"] is True and edited.json()["updated_at"]
    # 空名称被拒
    assert (
        client.patch(
            f"/api/admin/templates/{template['id']}", headers=admin, json={"name": "   "}
        ).status_code
        == 400
    )

    # 管理员能看到未上架内容，用户端看不到
    toggled = client.patch(f"/api/admin/templates/{template['id']}/toggle", headers=admin)
    assert toggled.json()["active"] is False
    assert client.get("/api/templates?category=graduation").json() == []
    assert client.get("/api/admin/templates?active=false", headers=admin).json()[0][
        "id"
    ] == template["id"]

    deleted = client.delete(f"/api/admin/templates/{template['id']}", headers=admin)
    assert deleted.status_code == 200 and deleted.json()["deleted"] == template["id"]
    assert client.get("/api/admin/templates", headers=admin).json() == []
    assert client.delete(f"/api/admin/templates/{template['id']}", headers=admin).status_code == 404
    # 普通用户不能动模板
    assert client.post("/api/admin/templates", headers=user, json={"name": "x"}).status_code == 403


def test_template_referenced_by_task_must_be_unlisted_not_deleted(client):
    admin = account(client, "boss", "admin")
    template = client.post(
        "/api/admin/templates", headers=admin, json={"name": "职业形象照", "category": "professional"}
    ).json()
    with SessionLocal() as db:
        owner = db.query(User).filter_by(username="boss").one()
        photo = Photo(user_id=owner.id, filename="p.jpg", path="/files/uploads/p.jpg", consent=True)
        db.add(photo)
        db.flush()
        db.add(Task(user_id=owner.id, photo_id=photo.id, template_id=template["id"], status="done"))
        db.commit()

    blocked = client.delete(f"/api/admin/templates/{template['id']}", headers=admin)
    assert blocked.status_code == 409 and "下架" in blocked.json()["detail"]
    assert client.patch(f"/api/admin/templates/{template['id']}/toggle", headers=admin).status_code == 200


def test_template_image_upload_visible_only_when_active(client):
    admin = account(client, "boss", "admin")
    template = client.post(
        "/api/admin/templates", headers=admin, json={"name": "蓝底背景", "category": "background"}
    ).json()

    stream = io.BytesIO()
    Image.new("RGB", (256, 256), "blue").save(stream, "JPEG")
    uploaded = client.post(
        f"/api/admin/templates/{template['id']}/image",
        headers=admin,
        files={"file": ("bg.jpg", stream.getvalue(), "image/jpeg")},
    )
    assert uploaded.status_code == 200, uploaded.text
    image_path = uploaded.json()["image_path"]
    assert image_path.startswith("/files/templates/")
    name = image_path.rsplit("/", 1)[-1]
    try:
        assert client.get(f"/files/templates/{name}").status_code == 200
        client.patch(f"/api/admin/templates/{template['id']}/toggle", headers=admin)
        # api/assets.py 只对已上架模板开放素材地址
        assert client.get(f"/files/templates/{name}").status_code == 404
        # 非图片被拒
        bad = client.post(
            f"/api/admin/templates/{template['id']}/image",
            headers=admin,
            files={"file": ("x.txt", b"not an image", "text/plain")},
        )
        assert bad.status_code == 400
    finally:
        (settings.TEMPLATE_DIR / name).unlink(missing_ok=True)


# ------------------------------------------------------------------ F33 售后


def test_refund_after_sale_flow_marks_order_refunded(client):
    buyer = account(client, "buyer")
    staff = account(client, "staff", "staff")
    order = paid_order(client, buyer, "buyer")

    # 别人的订单不能替他发起售后
    assert (
        client.post(
            f"/api/orders/{order['id']}/after-sales",
            headers=staff,
            json={"type": "refund", "reason": "冒充"},
        ).status_code
        == 404
    )

    ticket = client.post(
        f"/api/orders/{order['id']}/after-sales",
        headers=buyer,
        json={"type": "refund", "reason": "成片与预期不符"},
    ).json()
    assert ticket["type_label"] == "退款" and ticket["status_label"] == "待处理"
    assert ticket["order_no"] == order["order_no"] and ticket["username"] == "buyer"
    assert order_detail(client, buyer, order["id"])["status"] == "after_sale"

    # 同一订单只能有一个未结工单
    assert (
        client.post(
            f"/api/orders/{order['id']}/after-sales",
            headers=buyer,
            json={"type": "redo", "reason": "再来一次"},
        ).status_code
        == 409
    )
    assert len(client.get(f"/api/orders/{order['id']}/after-sales", headers=buyer).json()) == 1

    queue = client.get("/api/admin/after-sales?status=pending", headers=staff).json()
    assert queue["total"] == 1 and queue["items"][0]["id"] == ticket["id"]
    # 通过售后必须写处理说明
    assert (
        client.patch(
            f"/api/admin/after-sales/{ticket['id']}",
            headers=staff,
            json={"status": "approved", "resolution": ""},
        ).status_code
        == 400
    )

    handled = client.patch(
        f"/api/admin/after-sales/{ticket['id']}",
        headers=staff,
        json={"status": "approved", "resolution": "已原路退回"},
    )
    assert handled.status_code == 200, handled.text
    assert handled.json()["status"] == "done" and handled.json()["handler_name"] == "staff"
    detail = order_detail(client, buyer, order["id"])
    assert detail["status"] == "refunded" and detail["after_sales"][0]["resolution"] == "已原路退回"


def test_redo_and_rejected_after_sale_restore_order_status(client):
    buyer = account(client, "buyer")
    staff = account(client, "staff", "staff")

    redo_order = paid_order(client, buyer, "buyer")
    redo = client.post(
        f"/api/orders/{redo_order['id']}/after-sales",
        headers=buyer,
        json={"type": "redo", "reason": "背景不满意"},
    ).json()
    client.patch(
        f"/api/admin/after-sales/{redo['id']}",
        headers=staff,
        json={"status": "approved", "resolution": "免费重做"},
    )
    assert order_detail(client, buyer, redo_order["id"])["status"] == "producing"
    # 工单收口时订单已在制作中，不再回滚
    finished = client.patch(
        f"/api/admin/after-sales/{redo['id']}",
        headers=staff,
        json={"status": "done", "resolution": "重做完成"},
    )
    assert finished.json()["status"] == "done"
    assert order_detail(client, buyer, redo_order["id"])["status"] == "producing"

    rejected_order = paid_order(client, buyer, "buyer")
    rejected = client.post(
        f"/api/orders/{rejected_order['id']}/after-sales",
        headers=buyer,
        json={"type": "complaint", "reason": "客服态度"},
    ).json()
    assert order_detail(client, buyer, rejected_order["id"])["status"] == "after_sale"
    handled = client.patch(
        f"/api/admin/after-sales/{rejected['id']}",
        headers=staff,
        json={"status": "rejected", "resolution": "已核实无问题"},
    )
    assert handled.json()["status"] == "rejected" and handled.json()["resolved_at"]
    # 驳回后订单回到售后前的状态
    assert order_detail(client, buyer, rejected_order["id"])["status"] == "paid"


# ------------------------------------------------------------------ F34 内容审核


def test_content_review_marks_works_and_complaint_flags_for_review(client):
    buyer = account(client, "buyer")
    staff = account(client, "staff", "staff")
    work_id = make_work("buyer", title="待审作品")

    listed = client.get("/api/admin/works?review_status=none", headers=staff).json()
    assert listed["total"] == 1 and listed["items"][0]["id"] == work_id
    assert listed["items"][0]["review_status_label"] == "未送审"
    assert listed["items"][0]["username"] == "buyer"

    rejected = client.patch(
        f"/api/admin/works/{work_id}/review",
        headers=staff,
        json={"status": "rejected", "note": "含违规文字"},
    )
    assert rejected.status_code == 200 and rejected.json()["review_status_label"] == "已驳回"
    assert rejected.json()["reviewed_by"] and rejected.json()["reviewed_at"]
    # 驳回必须说明原因
    assert (
        client.patch(
            f"/api/admin/works/{work_id}/review", headers=staff, json={"status": "rejected"}
        ).status_code
        == 400
    )
    assert client.get("/api/admin/works?review_status=rejected", headers=staff).json()["total"] == 1
    assert client.patch("/api/admin/works/999999/review", headers=staff, json={"status": "approved"}).status_code == 404

    # 投诉工单通过后，订单作品自动被标记为待审核（生成内容审核标记）
    order = paid_order(client, buyer, "buyer")
    ticket = client.post(
        f"/api/orders/{order['id']}/after-sales",
        headers=buyer,
        json={"type": "complaint", "reason": "生成内容不合适"},
    ).json()
    client.patch(
        f"/api/admin/after-sales/{ticket['id']}",
        headers=staff,
        json={"status": "approved", "resolution": "转内容审核"},
    )
    flagged = client.get("/api/admin/works?review_status=pending", headers=staff).json()
    assert [item["id"] for item in flagged["items"]] == [order["work_id"]]
    assert "投诉工单" in flagged["items"][0]["review_note"]


# ------------------------------------------------------------------ F35 运营统计


def test_stats_overview_reports_users_orders_works_and_revenue(client):
    admin = account(client, "boss", "admin")
    buyer = account(client, "buyer")
    order = paid_order(client, buyer, "buyer")

    response = client.get("/api/admin/stats?days=7", headers=admin)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["user_total"] == 2
    assert data["user_by_role"] == {"admin": 1, "user": 1}
    assert data["user_active"] == 2 and data["user_disabled"] == 0
    assert data["work_total"] == 1 and data["work_by_category"] == {"idphoto": 1}
    assert data["work_by_review"] == {"none": 1}
    assert data["order_total"] == 1 and data["order_by_status"] == {"paid": 1}
    assert data["order_paid"] == 1 and data["order_delivered"] == 0
    assert data["revenue"] == order["amount"] and data["refunded_amount"] == 0.0
    assert data["payment_total"] == 1 and data["payment_by_status"] == {"success": 1}
    assert data["after_sale_total"] == 0
    assert data["generated_at"]

    # 近 7 天趋势：桶数量固定，成交额落在其中之一
    assert len(data["trend"]) == 7
    assert sum(point["orders"] for point in data["trend"]) == 1
    assert round(sum(point["amount"] for point in data["trend"]), 2) == order["amount"]


def test_stats_excludes_cancelled_orders_from_revenue(client):
    admin = account(client, "boss", "admin")
    buyer = account(client, "buyer")
    order = place_order(client, buyer, make_work("buyer"))
    client.post(f"/api/orders/{order['id']}/cancel", headers=buyer)

    data = client.get("/api/admin/stats", headers=admin).json()
    assert data["order_by_status"] == {"cancelled": 1}
    assert data["revenue"] == 0.0
    assert round(sum(point["amount"] for point in data["trend"]), 2) == 0.0
    assert sum(point["orders"] for point in data["trend"]) == 1


# ------------------------------------------------------------------ F36 日志与监控


def test_audit_log_records_key_operations_with_filters(client):
    admin = account(client, "boss", "admin")
    buyer = account(client, "buyer")
    order = place_order(client, buyer, make_work("buyer"))
    client.post(f"/api/orders/{order['id']}/pay", headers=buyer, json={})

    logs = client.get("/api/admin/logs", headers=admin).json()
    actions = [row["action"] for row in logs["items"]]
    assert "order.create" in actions and "order.pay" in actions
    assert logs["total"] >= 2
    # 最新一条在最前面，且记录了操作人
    assert logs["items"][0]["actor_name"] == "buyer"
    assert logs["items"][0]["target_type"] == "order"
    assert logs["items"][0]["detail"]

    paid_logs = client.get("/api/admin/logs?action=order.pay", headers=admin).json()
    assert paid_logs["total"] == 1 and paid_logs["items"][0]["level"] == "info"

    with SessionLocal() as db:
        buyer_id = db.query(User).filter_by(username="buyer").one().id
    by_actor = client.get(f"/api/admin/logs?actor_id={buyer_id}", headers=admin).json()
    assert by_actor["total"] >= 2

    # 角色调整会被记成 warning 级别
    client.patch(f"/api/admin/users/{buyer_id}", headers=admin, json={"role": "staff"})
    warnings = client.get("/api/admin/logs?level=warning", headers=admin).json()
    assert any(row["action"] == "user.role_change" for row in warnings["items"])


def test_monitor_surfaces_payment_and_task_anomalies(client):
    admin = account(client, "boss", "admin")
    buyer = account(client, "buyer")
    order = place_order(client, buyer, make_work("buyer"))
    client.post(f"/api/orders/{order['id']}/pay", headers=buyer, json={"outcome": "unknown"})

    monitor = client.get("/api/admin/monitor", headers=admin)
    assert monitor.status_code == 200, monitor.text
    data = monitor.json()
    assert data["unknown_payments"] == 1
    assert data["pending_after_sales"] == 0
    assert data["stale_pending_orders"] == 0
    assert data["generated_at"]
    # 支付异常会写 warning 级审计日志，监控接口把它列出来
    assert data["recent_errors"]
    assert all(row["level"] == "warning" for row in data["recent_errors"])
    assert any(row["action"] == "order.pay_failed" for row in data["recent_errors"])


# ------------------------------------------------------------------ 数据库迁移


def test_member_d_migration_is_repeatable_and_preserves_legacy_rows(tmp_path):
    """老开发库要能平滑补列；重复执行不报错，既有数据不丢。"""
    from sqlalchemy import create_engine, text

    from app.core.migrations import migrate_schema

    engine = create_engine(f"sqlite:///{tmp_path / 'legacy-d.db'}")
    with engine.begin() as db:
        db.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT)"))
        db.execute(text("INSERT INTO users VALUES (1, 'legacy-user')"))
        db.execute(
            text(
                "CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER, "
                "work_id INTEGER, amount FLOAT, status TEXT)"
            )
        )
        db.execute(text("INSERT INTO orders VALUES (1, 1, 1, 19.9, 'paid')"))

    migrate_schema(engine)
    migrate_schema(engine)

    with engine.connect() as db:
        order_no, item_name, quantity, unit_price, status = db.execute(
            text("SELECT order_no, item_name, quantity, unit_price, status FROM orders")
        ).one()
        assert order_no == "LS1"
        assert item_name and quantity == 1 and unit_price == 19.9
        # 老订单的状态不被迁移改写
        assert status == "paid"
        assert db.execute(text("SELECT active FROM users")).one()[0] == 1
        assert db.execute(text("SELECT username FROM users")).one()[0] == "legacy-user"
    engine.dispose()
