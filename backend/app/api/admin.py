"""F22 模板选择（公开接口）+ F31–F36 后台管理（成员D）。

权限划分（F31 RBAC 三角色）：
- 普通用户 user：只能操作自己的订单、作品与售后；
- 工作人员 staff：可处理订单制作/交付、支付对账、售后工单、内容审核；
- 管理员 admin：拥有全部权限，额外管理用户角色与模板内容、查看运营统计与审计日志。
"""

from datetime import timedelta
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.deps import get_db, require_admin, require_staff
from ..models import AfterSale, AuditLog, Order, Payment, Photo, Task, Template, User, Work
from ..schemas import (
    AdminUserOut,
    AdminUserPageOut,
    AdminUserUpdateIn,
    AfterSaleHandleIn,
    AfterSaleOut,
    AfterSalePageOut,
    AuditLogOut,
    AuditLogPageOut,
    MonitorOut,
    OrderOut,
    OrderStatusIn,
    PaymentConfirmIn,
    PaymentOut,
    PaymentPageOut,
    RevenuePoint,
    StatsOverviewOut,
    TemplateIn,
    TemplateOut,
    TemplateUpdateIn,
    WorkReviewIn,
    WorkReviewOut,
    WorkReviewPageOut,
)
from ..services import audit
from ..services.order_flow import (
    AFTER_SALE_OPEN_STATUSES,
    ORDER_AFTER_SALE,
    ORDER_CANCELLED,
    ORDER_DELIVERED,
    ORDER_PAID,
    ORDER_PENDING,
    ORDER_PRODUCING,
    ORDER_REFUNDED,
    PAYMENT_FAILED,
    PAYMENT_NEEDS_CONFIRM,
    PAYMENT_SUCCESS,
    after_sale_out,
    apply_transition,
    now,
    order_out,
    order_status_label,
    payment_out,
    payment_status_label,
    review_status_label,
    role_label,
)
from ..services.photo_tools import MAX_SIZE, decode_image

templates_router = APIRouter(prefix="/api/templates", tags=["templates"])
admin_router = APIRouter(prefix="/api/admin", tags=["admin"])

# 已收款的订单状态（售后中仍视为已收款，退款后才冲减）
COLLECTED_STATUSES = (ORDER_PAID, ORDER_PRODUCING, ORDER_DELIVERED, ORDER_AFTER_SALE)


# ------------------------------------------------------------------ 公共模板


@templates_router.get("", response_model=list[TemplateOut])
def list_templates(
    category: str | None = None, type: str | None = None, db: Session = Depends(get_db)
):
    """F22 模板列表（登录用户可见的公开数据；未登录也可浏览）。"""
    query = db.query(Template).filter(Template.active.is_(True))
    selected = category or type
    if selected:
        query = query.filter(Template.category == selected)
    return query.order_by(Template.sort_order, Template.id.desc()).all()


# ------------------------------------------------------------------ 内部工具


def _count_by(db: Session, column) -> dict[str, int]:
    """按某列分组计数，返回 {值: 数量}（用于统计看板与状态分布）。"""
    rows = db.query(column, func.count()).group_by(column).all()
    return {str(key): int(total) for key, total in rows}


def _active_admins(db: Session) -> int:
    return db.query(User).filter(User.role == "admin", User.active.is_(True)).count()


def _template_payload(template: Template) -> TemplateOut:
    return TemplateOut.model_validate(template)


def _work_review_payload(work: Work, username: str = "") -> WorkReviewOut:
    data = WorkReviewOut.model_validate(work)
    data.username = username
    data.review_status_label = review_status_label(work.review_status)
    return data


# ------------------------------------------------------------------ F32 模板与内容管理


@admin_router.get("/templates", response_model=list[TemplateOut])
def admin_list_templates(
    category: str | None = None,
    active: bool | None = None,
    q: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """F32 管理端模板列表：包含未上架内容，支持按分类/状态/名称筛选。"""
    query = db.query(Template)
    if category:
        query = query.filter(Template.category == category)
    if active is not None:
        query = query.filter(Template.active.is_(active))
    if q:
        query = query.filter(Template.name.like(f"%{q.strip()}%"))
    return query.order_by(Template.sort_order, Template.id.desc()).all()


@admin_router.post("/templates", response_model=TemplateOut)
def create_template(
    body: TemplateIn,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_admin),
):
    """F32 新增模板/背景素材。"""
    if not body.name.strip():
        raise HTTPException(status_code=400, detail="模板名称不能为空")
    template = Template(**body.model_dump())
    template.name = body.name.strip()
    db.add(template)
    db.flush()
    audit.record(
        db,
        audit.ACTION_TEMPLATE_CREATE,
        actor=actor,
        target_type="template",
        target_id=template.id,
        ip=audit.client_ip(request),
        detail={"name": template.name, "category": template.category, "active": template.active},
    )
    db.commit()
    db.refresh(template)
    return _template_payload(template)


@admin_router.patch("/templates/{template_id}", response_model=TemplateOut)
def update_template(
    template_id: int,
    body: TemplateUpdateIn,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_admin),
):
    """F32 编辑模板与背景素材；只更新请求里出现的字段。"""
    template = db.get(Template, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="模板不存在")
    changes = body.model_dump(exclude_unset=True)
    for field, value in changes.items():
        if isinstance(value, str):
            value = value.strip()
            if field in ("name", "category") and not value:
                raise HTTPException(status_code=400, detail=f"{field} 不能为空")
        setattr(template, field, value)
    if changes:
        template.updated_at = now()
        audit.record(
            db,
            audit.ACTION_TEMPLATE_UPDATE,
            actor=actor,
            target_type="template",
            target_id=template.id,
            ip=audit.client_ip(request),
            detail={"fields": sorted(changes)},
        )
    db.commit()
    db.refresh(template)
    return _template_payload(template)


@admin_router.patch("/templates/{template_id}/toggle", response_model=TemplateOut)
def toggle_template(
    template_id: int,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_admin),
):
    """F32 上架/下架切换。"""
    template = db.get(Template, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="模板不存在")
    template.active = not template.active
    template.updated_at = now()
    audit.record(
        db,
        audit.ACTION_TEMPLATE_TOGGLE,
        actor=actor,
        target_type="template",
        target_id=template.id,
        ip=audit.client_ip(request),
        detail={"name": template.name, "active": template.active},
    )
    db.commit()
    db.refresh(template)
    return _template_payload(template)


@admin_router.delete("/templates/{template_id}")
def delete_template(
    template_id: int,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_admin),
):
    """F32 删除模板；已被生成任务引用的模板只能下架，避免历史任务失去参照。"""
    template = db.get(Template, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="模板不存在")
    referenced = db.query(Task).filter(Task.template_id == template.id).count()
    if referenced:
        raise HTTPException(
            status_code=409,
            detail=f"该模板已被 {referenced} 个生成任务引用，请改为下架",
        )
    audit.record(
        db,
        audit.ACTION_TEMPLATE_DELETE,
        actor=actor,
        level=audit.LEVEL_WARNING,
        target_type="template",
        target_id=template.id,
        ip=audit.client_ip(request),
        detail={"name": template.name, "category": template.category},
    )
    db.delete(template)
    db.commit()
    return {"deleted": template_id}


@admin_router.post("/templates/{template_id}/image", response_model=TemplateOut)
async def upload_template_image(
    template_id: int,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    actor: User = Depends(require_admin),
):
    """F32 上传模板/背景素材图片。

    图片落在 TEMPLATE_DIR，公开地址 /files/templates/<name> 只对"已上架"的
    模板开放（见 api/assets.py），因此上传后需要上架才能被用户端看到。
    """
    template = db.get(Template, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="模板不存在")
    data = await file.read(MAX_SIZE + 1)
    await file.close()
    if len(data) > MAX_SIZE:
        raise HTTPException(status_code=413, detail="图片不能超过 10MB")
    image = decode_image(data)
    settings.TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)
    name = f"template_{uuid4().hex}.jpg"
    image.save(settings.TEMPLATE_DIR / name, format="JPEG", quality=95, dpi=(300, 300))
    template.image_path = f"/files/templates/{name}"
    template.updated_at = now()
    audit.record(
        db,
        audit.ACTION_TEMPLATE_UPLOAD,
        actor=actor,
        target_type="template",
        target_id=template.id,
        ip=audit.client_ip(request),
        detail={"image_path": template.image_path, "filename": (file.filename or "")[:120]},
    )
    db.commit()
    db.refresh(template)
    return _template_payload(template)


# ------------------------------------------------------------------ F31 用户与权限


@admin_router.get("/users", response_model=AdminUserPageOut)
def list_users(
    role: str | None = None,
    active: bool | None = None,
    q: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """F31 用户列表：按角色/状态/关键字筛选，带订单与作品数量。"""
    query = db.query(User)
    if role:
        query = query.filter(User.role == role)
    if active is not None:
        query = query.filter(User.active.is_(active))
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(User.username.like(like) | User.display_name.like(like))
    total = query.count()
    rows = query.order_by(User.id).offset((page - 1) * page_size).limit(page_size).all()

    ids = [row.id for row in rows] or [0]
    order_counts = dict(
        db.query(Order.user_id, func.count(Order.id)).filter(Order.user_id.in_(ids))
        .group_by(Order.user_id)
        .all()
    )
    work_counts = dict(
        db.query(Work.user_id, func.count(Work.id)).filter(Work.user_id.in_(ids))
        .group_by(Work.user_id)
        .all()
    )
    items = []
    for row in rows:
        data = AdminUserOut.model_validate(row)
        data.role_label = role_label(row.role)
        data.order_count = int(order_counts.get(row.id, 0))
        data.work_count = int(work_counts.get(row.id, 0))
        items.append(data)
    return AdminUserPageOut(total=total, page=page, page_size=page_size, items=items)


@admin_router.patch("/users/{user_id}", response_model=AdminUserOut)
def update_user(
    user_id: int,
    body: AdminUserUpdateIn,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_admin),
):
    """F31 调整角色 / 启停账号；保证系统始终至少有一个启用状态的管理员。"""
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    ip = audit.client_ip(request)

    if body.role is not None and body.role != target.role:
        if target.id == actor.id:
            raise HTTPException(status_code=409, detail="不能修改自己的角色，请由其他管理员操作")
        if target.role == "admin" and target.active and _active_admins(db) <= 1:
            raise HTTPException(status_code=409, detail="系统至少需要保留一个启用状态的管理员")
        previous = target.role
        target.role = body.role
        audit.record(
            db, audit.ACTION_USER_ROLE, actor=actor, level=audit.LEVEL_WARNING,
            target_type="user", target_id=target.id, ip=ip,
            detail={"username": target.username, "from": previous, "to": body.role},
        )

    if body.active is not None and body.active != target.active:
        if target.id == actor.id:
            raise HTTPException(status_code=409, detail="不能停用自己的账号")
        if not body.active and target.role == "admin" and _active_admins(db) <= 1:
            raise HTTPException(status_code=409, detail="系统至少需要保留一个启用状态的管理员")
        target.active = body.active
        audit.record(
            db, audit.ACTION_USER_ACTIVE, actor=actor, level=audit.LEVEL_WARNING,
            target_type="user", target_id=target.id, ip=ip,
            detail={"username": target.username, "active": body.active},
        )

    if body.display_name is not None or body.email is not None:
        if body.display_name is not None:
            target.display_name = body.display_name.strip()
        if body.email is not None:
            target.email = body.email.strip()
        audit.record(
            db, audit.ACTION_USER_UPDATE, actor=actor, target_type="user", target_id=target.id, ip=ip,
            detail={"display_name": target.display_name, "email": target.email},
        )

    db.commit()
    db.refresh(target)
    data = AdminUserOut.model_validate(target)
    data.role_label = role_label(target.role)
    data.order_count = db.query(Order).filter(Order.user_id == target.id).count()
    data.work_count = db.query(Work).filter(Work.user_id == target.id).count()
    return data


# ------------------------------------------------------------------ F28/F29/F30 后台订单


@admin_router.get("/orders", response_model=list[OrderOut])
def admin_list_orders(
    status: str | None = None,
    user_id: int | None = None,
    q: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    """F28 后台订单列表（工作人员/管理员）。"""
    query = db.query(Order)
    if status:
        query = query.filter(Order.status == status)
    if user_id:
        query = query.filter(Order.user_id == user_id)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(Order.order_no.like(like) | Order.item_name.like(like))
    rows = query.order_by(Order.id.desc()).limit(limit).all()
    return [order_out(row) for row in rows]


@admin_router.post("/orders/{order_id}/status", response_model=OrderOut)
def admin_change_order_status(
    order_id: int,
    body: OrderStatusIn,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_staff),
):
    """F28 后台推进订单状态（制作中/已交付/退款等），仍受状态机约束。"""
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="订单不存在")
    apply_transition(
        db, order, body.status, actor=actor, ip=audit.client_ip(request),
        detail={"note": body.note.strip(), "by": "staff"},
    )
    if body.status == ORDER_DELIVERED and not order.delivered_at:
        order.delivered_at = now()
        work = db.get(Work, order.work_id)
        if work is not None and not order.delivery_path:
            order.delivery_path = work.image_path
    db.commit()
    db.refresh(order)
    return order_out(order)


@admin_router.get("/payments", response_model=PaymentPageOut)
def admin_list_payments(
    status: str | None = None,
    order_id: int | None = None,
    needs_confirm: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    """F29 支付流水查询与对账；needs_confirm=true 只看待人工确认的异常流水。"""
    query = db.query(Payment)
    if status:
        query = query.filter(Payment.status == status)
    if order_id:
        query = query.filter(Payment.order_id == order_id)
    if needs_confirm:
        query = query.filter(Payment.status.in_(tuple(PAYMENT_NEEDS_CONFIRM)))
    total = query.count()
    rows = (
        query.order_by(Payment.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    )
    order_numbers = {
        order.id: order.order_no or ""
        for order in db.query(Order).filter(
            Order.id.in_({row.order_id for row in rows} or {0})
        ).all()
    }
    items = [payment_out(row, order_numbers.get(row.order_id, "")) for row in rows]
    return PaymentPageOut(total=total, page=page, page_size=page_size, items=items)


@admin_router.post("/payments/{payment_id}/confirm", response_model=PaymentOut)
def confirm_payment(
    payment_id: int,
    body: PaymentConfirmIn,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_staff),
):
    """F29 人工确认待确认/支付中的流水，用于回调丢失后的对账。"""
    payment = db.get(Payment, payment_id)
    if payment is None:
        raise HTTPException(status_code=404, detail="支付流水不存在")
    if payment.status not in PAYMENT_NEEDS_CONFIRM:
        raise HTTPException(
            status_code=400,
            detail=f"当前状态「{payment_status_label(payment.status)}」无需确认",
        )
    order = db.get(Order, payment.order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="支付流水关联的订单不存在")

    if body.status == "success" and order.status != ORDER_PENDING:
        raise HTTPException(
            status_code=409,
            detail=f"订单当前状态「{order_status_label(order.status)}」不是待支付，不能重复确认收款",
        )

    payment.status = PAYMENT_SUCCESS if body.status == "success" else PAYMENT_FAILED
    payment.updated_at = now()
    if payment.status == PAYMENT_SUCCESS:
        payment.trade_no = body.trade_no.strip() or payment.trade_no or f"MANUAL{payment.payment_no}"
        payment.paid_at = now()
        payment.fail_reason = ""
        apply_transition(
            db, order, ORDER_PAID, actor=actor, action=audit.ACTION_ORDER_PAY,
            ip=audit.client_ip(request),
            detail={"payment_no": payment.payment_no, "confirmed_by": actor.username},
        )
    else:
        payment.fail_reason = body.note.strip() or "人工确认为支付失败"
    audit.record(
        db, audit.ACTION_ORDER_PAY_FAILED if body.status != "success" else audit.ACTION_ORDER_PAY,
        actor=actor,
        level=audit.LEVEL_WARNING if body.status != "success" else audit.LEVEL_INFO,
        target_type="payment", target_id=payment.id, ip=audit.client_ip(request),
        detail={"order_id": order.id, "status": payment.status, "note": body.note.strip()},
    )
    db.commit()
    db.refresh(payment)
    return payment_out(payment, order.order_no or "")


# ------------------------------------------------------------------ F33 售后


def _after_sale_items(db: Session, tickets: list[AfterSale]) -> list[AfterSaleOut]:
    order_numbers = {
        order.id: order.order_no or ""
        for order in db.query(Order).filter(
            Order.id.in_({item.order_id for item in tickets} or {0})
        ).all()
    }
    user_ids = {item.user_id for item in tickets} | {
        item.handler_id for item in tickets if item.handler_id
    }
    names = {
        user.id: user.username
        for user in db.query(User).filter(User.id.in_(user_ids or {0})).all()
    }
    return [
        after_sale_out(
            ticket,
            order_numbers.get(ticket.order_id, ""),
            names.get(ticket.user_id, ""),
            names.get(ticket.handler_id, ""),
        )
        for ticket in tickets
    ]


@admin_router.get("/after-sales", response_model=AfterSalePageOut)
def list_after_sales(
    status: str | None = None,
    type: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    """F33 售后工单列表（工作人员/管理员）。"""
    query = db.query(AfterSale)
    if status:
        query = query.filter(AfterSale.status == status)
    if type:
        query = query.filter(AfterSale.type == type)
    total = query.count()
    rows = (
        query.order_by(AfterSale.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    )
    return AfterSalePageOut(
        total=total, page=page, page_size=page_size, items=_after_sale_items(db, rows)
    )


@admin_router.patch("/after-sales/{ticket_id}", response_model=AfterSaleOut)
def handle_after_sale(
    ticket_id: int,
    body: AfterSaleHandleIn,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_staff),
):
    """F33 处理售后工单：退款→订单已退款；重做→订单回到制作中；驳回→回到售后前状态。"""
    ticket = db.get(AfterSale, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="售后工单不存在")
    order = db.get(Order, ticket.order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="售后工单关联的订单不存在")
    resolution = body.resolution.strip()
    if body.status in ("rejected", "approved") and not resolution:
        raise HTTPException(status_code=400, detail="驳回或通过售后必须填写处理说明")

    ticket.status = body.status
    ticket.resolution = resolution
    ticket.handler_id = actor.id
    ticket.updated_at = now()
    if body.status in ("approved", "rejected", "done"):
        ticket.resolved_at = ticket.updated_at

    restore = ticket.order_status_before or ORDER_DELIVERED
    ip = audit.client_ip(request)
    if body.status == "approved":
        if ticket.type == "refund":
            apply_transition(
                db, order, ORDER_REFUNDED, actor=actor, ip=ip,
                detail={"after_sale_id": ticket.id, "type": ticket.type},
            )
            # 退款执行完毕，工单直接收口
            ticket.status = "done"
            ticket.resolved_at = ticket.resolved_at or now()
        elif ticket.type == "redo":
            apply_transition(
                db, order, ORDER_PRODUCING, actor=actor, ip=ip,
                detail={"after_sale_id": ticket.id, "type": ticket.type},
            )
        else:
            # 投诉不涉及退款重做：订单回到售后前状态，并把作品置为待审核（F34）
            if order.status == ORDER_AFTER_SALE:
                apply_transition(
                    db, order, restore, actor=actor, ip=ip,
                    detail={"after_sale_id": ticket.id, "type": ticket.type},
                )
            work = db.get(Work, order.work_id)
            if work is not None:
                work.review_status = "pending"
                work.review_note = f"投诉工单 #{ticket.id} 通过，待内容审核"
    elif body.status in ("rejected", "done") and order.status == ORDER_AFTER_SALE:
        apply_transition(
            db, order, restore, actor=actor, ip=ip,
            detail={"after_sale_id": ticket.id, "resolution": resolution},
        )

    audit.record(
        db, audit.ACTION_AFTER_SALE_HANDLE, actor=actor,
        level=audit.LEVEL_WARNING if body.status == "rejected" else audit.LEVEL_INFO,
        target_type="after_sale", target_id=ticket.id, ip=ip,
        detail={
            "order_id": order.id,
            "type": ticket.type,
            "status": ticket.status,
            "order_status": order.status,
        },
    )
    db.commit()
    db.refresh(ticket)
    return _after_sale_items(db, [ticket])[0]


# ------------------------------------------------------------------ F34 内容审核


@admin_router.get("/works", response_model=WorkReviewPageOut)
def list_works_for_review(
    review_status: str | None = None,
    category: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    """F34 生成内容审核列表：默认按审核标记筛选。"""
    query = db.query(Work)
    if review_status:
        query = query.filter(Work.review_status == review_status)
    if category:
        query = query.filter(Work.category == category)
    total = query.count()
    rows = query.order_by(Work.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    names = {
        user.id: user.username
        for user in db.query(User).filter(
            User.id.in_({row.user_id for row in rows} or {0})
        ).all()
    }
    items = [_work_review_payload(row, names.get(row.user_id, "")) for row in rows]
    return WorkReviewPageOut(total=total, page=page, page_size=page_size, items=items)


@admin_router.patch("/works/{work_id}/review", response_model=WorkReviewOut)
def review_work(
    work_id: int,
    body: WorkReviewIn,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_staff),
):
    """F34 给生成内容打审核标记（未送审/待审核/通过/驳回）。"""
    work = db.get(Work, work_id)
    if work is None:
        raise HTTPException(status_code=404, detail="作品不存在")
    if body.status == "rejected" and not body.note.strip():
        raise HTTPException(status_code=400, detail="驳回内容必须填写原因")
    work.review_status = body.status
    work.review_note = body.note.strip()
    work.reviewed_by = actor.id
    work.reviewed_at = now()
    audit.record(
        db, audit.ACTION_WORK_REVIEW, actor=actor,
        level=audit.LEVEL_WARNING if body.status == "rejected" else audit.LEVEL_INFO,
        target_type="work", target_id=work.id, ip=audit.client_ip(request),
        detail={"status": body.status, "note": work.review_note},
    )
    db.commit()
    db.refresh(work)
    owner = db.get(User, work.user_id)
    return _work_review_payload(work, owner.username if owner else "")


# ------------------------------------------------------------------ F35 运营统计


@admin_router.get("/stats", response_model=StatsOverviewOut)
def stats_overview(
    days: int = Query(14, ge=1, le=90),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """F35 运营统计看板：用户/照片/任务/作品/订单/支付/售后汇总 + 近 N 天趋势。"""
    generated = now()
    order_by_status = _count_by(db, Order.status)
    user_active = db.query(User).filter(User.active.is_(True)).count()
    user_total = db.query(User).count()

    revenue = float(
        db.query(func.coalesce(func.sum(Order.amount), 0.0))
        .filter(Order.status.in_(COLLECTED_STATUSES))
        .scalar()
        or 0.0
    )
    refunded = float(
        db.query(func.coalesce(func.sum(Order.amount), 0.0))
        .filter(Order.status == ORDER_REFUNDED)
        .scalar()
        or 0.0
    )

    # 近 N 天订单量与成交额趋势（按订单创建时间分桶）
    start = (generated - timedelta(days=days - 1)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    buckets = {
        (start + timedelta(days=offset)).strftime("%Y-%m-%d"): RevenuePoint(
            date=(start + timedelta(days=offset)).strftime("%Y-%m-%d")
        )
        for offset in range(days)
    }
    for order, created in db.query(Order, Order.created_at).filter(
        Order.created_at >= start
    ).all():
        if created is None:
            continue
        point = buckets.get(created.strftime("%Y-%m-%d"))
        if point is None:
            continue
        point.orders += 1
        # 已取消的订单不计入成交额
        if order.status != ORDER_CANCELLED:
            point.amount = round(point.amount + float(order.amount or 0.0), 2)

    return StatsOverviewOut(
        generated_at=generated,
        user_total=user_total,
        user_by_role=_count_by(db, User.role),
        user_active=user_active,
        user_disabled=user_total - user_active,
        photo_total=db.query(Photo).count(),
        photo_by_status=_count_by(db, Photo.status),
        task_total=db.query(Task).count(),
        task_by_status=_count_by(db, Task.status),
        task_failed=db.query(Task).filter(Task.status == "failed").count(),
        work_total=db.query(Work).count(),
        work_by_category=_count_by(db, Work.category),
        work_by_review=_count_by(db, Work.review_status),
        order_total=db.query(Order).count(),
        order_by_status=order_by_status,
        order_paid=sum(
            order_by_status.get(state, 0)
            for state in (ORDER_PAID, ORDER_PRODUCING, ORDER_DELIVERED, ORDER_AFTER_SALE)
        ),
        order_delivered=order_by_status.get(ORDER_DELIVERED, 0),
        revenue=round(revenue, 2),
        refunded_amount=round(refunded, 2),
        payment_total=db.query(Payment).count(),
        payment_by_status=_count_by(db, Payment.status),
        after_sale_total=db.query(AfterSale).count(),
        after_sale_by_status=_count_by(db, AfterSale.status),
        after_sale_pending=db.query(AfterSale)
        .filter(AfterSale.status.in_(AFTER_SALE_OPEN_STATUSES))
        .count(),
        trend=[buckets[key] for key in sorted(buckets)],
    )


# ------------------------------------------------------------------ F36 日志与监控


@admin_router.get("/logs", response_model=AuditLogPageOut)
def list_logs(
    action: str | None = None,
    level: str | None = None,
    actor_id: int | None = None,
    target_type: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """F36 操作审计日志：按动作/级别/操作人/对象类型过滤。"""
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action == action)
    if level:
        query = query.filter(AuditLog.level == level)
    if actor_id:
        query = query.filter(AuditLog.actor_id == actor_id)
    if target_type:
        query = query.filter(AuditLog.target_type == target_type)
    total = query.count()
    rows = query.order_by(AuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return AuditLogPageOut(
        total=total,
        page=page,
        page_size=page_size,
        items=[AuditLogOut.model_validate(row) for row in rows],
    )


@admin_router.get("/monitor", response_model=MonitorOut)
def monitor(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """F36 异常监控摘要：失败任务、待确认支付、积压售后、超时未支付订单与近期告警日志。"""
    generated = now()
    stale_cutoff = generated - timedelta(hours=24)
    recent_errors = (
        db.query(AuditLog)
        .filter(AuditLog.level.in_((audit.LEVEL_WARNING, audit.LEVEL_ERROR)))
        .order_by(AuditLog.id.desc())
        .limit(10)
        .all()
    )
    return MonitorOut(
        generated_at=generated,
        failed_tasks=db.query(Task).filter(Task.status == "failed").count(),
        pending_payments=db.query(Payment).filter(Payment.status.in_(("created", "pending"))).count(),
        unknown_payments=db.query(Payment).filter(Payment.status == "unknown").count(),
        pending_after_sales=db.query(AfterSale)
        .filter(AfterSale.status.in_(AFTER_SALE_OPEN_STATUSES))
        .count(),
        rejected_works=db.query(Work).filter(Work.review_status == "rejected").count(),
        stale_pending_orders=db.query(Order)
        .filter(Order.status == ORDER_PENDING, Order.created_at < stale_cutoff)
        .count(),
        recent_errors=[AuditLogOut.model_validate(row) for row in recent_errors],
    )
