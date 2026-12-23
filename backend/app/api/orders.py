"""F28 订单 / F29 在线支付 / F30 电子交付 / F33 售后（成员D，用户侧）。

支付说明：外部支付通道未接入，首期使用 `channel=mock` 的模拟支付，
验收材料中已注明模拟方式（对照《四人功能分工任务表》的说明）。
支付宝沙箱通道已预留，参数就绪后把 `_start_alipay_sandbox()` 接上即可。

订单一并保存作品、生成路线与关键参数快照（spec），满足"成员D 保存作品、
路线和关键参数并关联订单"的跨成员约定。
"""

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..core.deps import get_current_user, get_db
from ..models import AfterSale, Order, Payment, Task, User, Work
from ..schemas import (
    AfterSaleCreateIn,
    AfterSaleOut,
    DeliveryOut,
    OrderCreateIn,
    OrderDetailOut,
    OrderOut,
    OrderQuoteIn,
    OrderQuoteOut,
    PayIn,
    PaymentOut,
)
from ..services import audit
from ..services.orchestrator import settings_path
from ..services.order_flow import (
    AFTER_SALE_OPEN_STATUSES,
    AFTER_SALE_STATUSES,
    DELIVERABLE_STATUSES,
    ORDER_AFTER_SALE,
    ORDER_CANCELLED,
    ORDER_DELIVERED,
    ORDER_PAID,
    ORDER_PENDING,
    PAYMENT_CREATED,
    PAYMENT_FAILED,
    PAYMENT_SUCCESS,
    PAYMENT_UNKNOWN,
    after_sale_out,
    apply_transition,
    default_item_name,
    list_coupons,
    now,
    order_out,
    order_status_label,
    payment_out,
    quote_order_amount,
)

router = APIRouter(prefix="/api/orders", tags=["orders"])
payments_router = APIRouter(prefix="/api/payments", tags=["payments"])


def _load_own_order(db: Session, order_id: int, user: User) -> Order:
    order = db.get(Order, order_id)
    if order is None or order.user_id != user.id:
        raise HTTPException(status_code=404, detail="订单不存在")
    return order


def _load_own_payment(db: Session, payment_id: int, user: User) -> Payment:
    payment = db.get(Payment, payment_id)
    if payment is None or payment.user_id != user.id:
        raise HTTPException(status_code=404, detail="支付流水不存在")
    return payment


def _delivery_payload(order: Order, work: Work | None) -> DeliveryOut:
    available = order.status in DELIVERABLE_STATUSES and work is not None
    reason = ""
    if work is None:
        reason = "订单关联的作品不存在"
    elif order.status not in DELIVERABLE_STATUSES:
        reason = (
            "订单尚未支付，支付完成后即可交付"
            if order.status == ORDER_PENDING
            else f"当前状态「{order_status_label(order.status)}」不可交付"
        )
    return DeliveryOut(
        order_id=order.id,
        order_no=order.order_no or "",
        status=order.status,
        status_label=order_status_label(order.status),
        work_id=order.work_id,
        work_title=work.title if work else "",
        image_path=order.delivery_path or (work.image_path if work else ""),
        delivered_at=order.delivered_at,
        download_count=order.download_count,
        last_download_at=order.last_download_at,
        download_url=f"/api/orders/{order.id}/download" if available else "",
        available=available,
        reason=reason,
    )


# ------------------------------------------------------------------------ F28


@router.get("/coupons")
def available_coupons():
    """F29 返回当前可用优惠活动规则。"""
    return list_coupons()


@router.post("/quote", response_model=OrderQuoteOut)
def quote_order(
    body: OrderQuoteIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """F29 实时试算订单金额与优惠活动。"""
    work = db.get(Work, body.work_id)
    if work is None or work.user_id != user.id:
        raise HTTPException(status_code=404, detail="作品不存在")
    category = body.spec.category or work.category or "general"
    quoted = quote_order_amount(
        category, body.spec.spec, body.quantity, coupon_code=body.coupon_code
    )
    return OrderQuoteOut(**quoted, available_coupons=list_coupons())


@router.post("", response_model=OrderOut)
def create_order(
    body: OrderCreateIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """F28/F29 创建订单：记录商品、规格、原价、优惠与实付金额，状态初始为待支付。"""
    work = db.get(Work, body.work_id)
    if work is None or work.user_id != user.id:
        raise HTTPException(status_code=404, detail="作品不存在")
    category = body.spec.category or work.category or "general"
    # 前端历史上会传 amount=0（编辑器直接下单）；此时按价格表与优惠活动计算
    quoted = quote_order_amount(
        category,
        body.spec.spec,
        body.quantity,
        unit_price_override=body.unit_price,
        coupon_code=body.coupon_code,
    )
    unit_price = quoted["unit_price"]
    if body.amount is not None and body.amount > 0 and not body.coupon_code.strip():
        original_amount = round(body.amount, 2)
        discount_amount = 0.0
        amount = original_amount
        coupon_code = ""
    else:
        original_amount = quoted["original_amount"]
        discount_amount = quoted["discount_amount"]
        amount = quoted["final_amount"]
        coupon_code = quoted["coupon_code"]

    # 关联作品、生成路线与关键参数（跨成员约定：D 负责把订单与作品/参数绑定）
    task = db.get(Task, work.task_id) if work.task_id else None
    spec = {**body.spec.model_dump(), "category": category}
    if quoted["discount_detail"] and discount_amount > 0:
        spec["discount_detail"] = quoted["discount_detail"]
    if task is not None:
        spec.setdefault("route", task.route)
        spec["task_id"] = task.id
        spec["task_params"] = task.params or {}

    order = Order(
        user_id=user.id,
        work_id=work.id,
        amount=amount,
        unit_price=unit_price,
        original_amount=original_amount,
        discount_amount=discount_amount,
        coupon_code=coupon_code,
        quantity=body.quantity,
        item_name=body.item_name.strip() or default_item_name(category),
        spec=spec,
        contact=body.contact.strip(),
        remark=body.remark.strip(),
        status=ORDER_PENDING,
    )
    db.add(order)
    db.flush()
    audit.record(
        db,
        audit.ACTION_ORDER_CREATE,
        actor=user,
        target_type="order",
        target_id=order.id,
        ip=audit.client_ip(request),
        detail={
            "order_no": order.order_no,
            "work_id": work.id,
            "item_name": order.item_name,
            "amount": amount,
        },
    )
    db.commit()
    db.refresh(order)
    return order_out(order)


@router.get("", response_model=list[OrderOut])
def my_orders(
    status: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """F28 订单列表，可按状态过滤。"""
    query = db.query(Order).filter(Order.user_id == user.id)
    if status:
        query = query.filter(Order.status == status)
    return [order_out(order) for order in query.order_by(Order.id.desc()).all()]


@router.get("/{order_id}", response_model=OrderDetailOut)
def order_detail(
    order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """F28 订单详情：内嵌支付流水与售后工单。"""
    order = _load_own_order(db, order_id, user)
    work = db.get(Work, order.work_id)
    payments = (
        db.query(Payment).filter(Payment.order_id == order.id).order_by(Payment.id.desc()).all()
    )
    tickets = (
        db.query(AfterSale).filter(AfterSale.order_id == order.id).order_by(AfterSale.id.desc()).all()
    )
    data = OrderDetailOut(**order_out(order).model_dump())
    data.work_title = work.title if work else ""
    data.work_image_path = work.image_path if work else ""
    data.payments = [payment_out(item, order.order_no or "") for item in payments]
    data.after_sales = [after_sale_out(item, order.order_no or "", user.username) for item in tickets]
    return data


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_order(
    order_id: int,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """F28 待支付订单可取消；已支付订单请走售后流程。"""
    order = _load_own_order(db, order_id, user)
    apply_transition(
        db, order, ORDER_CANCELLED, actor=user, action=audit.ACTION_ORDER_CANCEL,
        ip=audit.client_ip(request),
    )
    db.commit()
    db.refresh(order)
    return order_out(order)


# ------------------------------------------------------------------------ F29


def _settle_mock_payment(
    db: Session, payment: Payment, order: Order, outcome: str, *, actor: User, ip: str
) -> None:
    """按模拟结果结算支付流水，并在成功时把订单推进到已支付。"""
    payment.updated_at = now()
    if outcome == "success":
        payment.status = PAYMENT_SUCCESS
        payment.trade_no = f"MOCK{payment.payment_no}"
        payment.paid_at = now()
        apply_transition(
            db, order, ORDER_PAID, actor=actor, action=audit.ACTION_ORDER_PAY, ip=ip,
            detail={"payment_no": payment.payment_no, "amount": payment.amount},
        )
        return
    payment.status = PAYMENT_FAILED if outcome == "failed" else PAYMENT_UNKNOWN
    payment.fail_reason = (
        "模拟支付失败（channel=mock）"
        if outcome == "failed"
        else "支付结果待确认：未收到支付回调，可在支付记录中查询或等待人工确认"
    )
    audit.record(
        db,
        audit.ACTION_ORDER_PAY_FAILED,
        actor=actor,
        level=audit.LEVEL_WARNING,
        target_type="payment",
        target_id=payment.id,
        ip=ip,
        detail={
            "order_id": order.id,
            "payment_no": payment.payment_no,
            "status": payment.status,
            "reason": payment.fail_reason,
        },
    )


@router.post("/{order_id}/pay", response_model=PaymentOut)
def pay_order(
    order_id: int,
    body: PayIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """F29 提交支付：每次尝试生成一条支付流水并反馈结果。

    模拟支付用 `outcome` 演示成功/失败/待确认三种结果；失败或待确认后
    订单仍为待支付，用户可以重新发起，历史流水全部保留可查。
    """
    order = _load_own_order(db, order_id, user)
    if order.status != ORDER_PENDING:
        raise HTTPException(
            status_code=400,
            detail=f"当前状态「{order_status_label(order.status)}」不可支付",
        )
    if order.amount < 0:
        raise HTTPException(status_code=400, detail="订单金额异常，无法支付")
    if body.channel == "alipay_sandbox":
        # 预留通道：接入后在此创建预下单并跳转，异步回调走 /api/orders/payment/callback
        raise HTTPException(
            status_code=503,
            detail="支付宝沙箱未配置商户参数，首期请使用模拟支付（channel=mock）",
        )

    payment = Payment(
        order_id=order.id,
        user_id=user.id,
        channel=body.channel,
        amount=order.amount,
        status=PAYMENT_CREATED,
    )
    db.add(payment)
    db.flush()
    _settle_mock_payment(db, payment, order, body.outcome, actor=user, ip=audit.client_ip(request))
    db.commit()
    db.refresh(payment)
    return payment_out(payment, order.order_no or "")


@router.get("/{order_id}/payments", response_model=list[PaymentOut])
def order_payments(
    order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """F29 某个订单的全部支付尝试记录。"""
    order = _load_own_order(db, order_id, user)
    rows = (
        db.query(Payment).filter(Payment.order_id == order.id).order_by(Payment.id.desc()).all()
    )
    return [payment_out(item, order.order_no or "") for item in rows]


@payments_router.get("", response_model=list[PaymentOut])
def my_payments(
    status: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """F29 支付记录查询：`status=unknown` 可筛出待确认等异常流水。"""
    query = db.query(Payment).filter(Payment.user_id == user.id)
    if status:
        query = query.filter(Payment.status == status)
    rows = query.order_by(Payment.id.desc()).limit(200).all()
    order_numbers = {
        order.id: order.order_no or ""
        for order in db.query(Order).filter(
            Order.id.in_({row.order_id for row in rows} or {0})
        ).all()
    }
    return [payment_out(row, order_numbers.get(row.order_id, "")) for row in rows]


@payments_router.get("/{payment_id}", response_model=PaymentOut)
def payment_detail(
    payment_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """F29 单条支付流水查询（支付后重新查询结果用这个接口）。"""
    payment = _load_own_payment(db, payment_id, user)
    order = db.get(Order, payment.order_id)
    return payment_out(payment, order.order_no if order else "")


# ------------------------------------------------------------------------ F30


@router.get("/{order_id}/delivery", response_model=DeliveryOut)
def delivery_info(
    order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """F30 交付信息：支付完成后 available=True，并给出下载地址。"""
    order = _load_own_order(db, order_id, user)
    return _delivery_payload(order, db.get(Work, order.work_id))


@router.post("/{order_id}/deliver", response_model=DeliveryOut)
def deliver_order(
    order_id: int,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """F30 电子交付：成片交付并把订单推进到已交付（用户确认收货走同一接口）。"""
    order = _load_own_order(db, order_id, user)
    work = db.get(Work, order.work_id)
    if work is None:
        raise HTTPException(status_code=404, detail="订单关联的作品不存在")
    if order.status not in DELIVERABLE_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"当前状态「{order_status_label(order.status)}」不可交付",
        )
    if order.status != ORDER_DELIVERED:
        apply_transition(
            db, order, ORDER_DELIVERED, actor=user, action=audit.ACTION_ORDER_DELIVER,
            ip=audit.client_ip(request), detail={"work_id": work.id},
        )
        order.delivery_path = order.delivery_path or work.image_path
        order.delivered_at = now()
        db.commit()
        db.refresh(order)
    return _delivery_payload(order, work)


@router.get("/{order_id}/download")
def download_delivery(
    order_id: int,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """F30 从订单历史再次下载成片；每次下载计数并留痕。"""
    order = _load_own_order(db, order_id, user)
    work = db.get(Work, order.work_id)
    if work is None:
        raise HTTPException(status_code=404, detail="订单关联的作品不存在")
    if order.status not in DELIVERABLE_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"当前状态「{order_status_label(order.status)}」不可下载交付件",
        )
    try:
        path = settings_path(order.delivery_path or work.image_path)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from None

    order.download_count += 1
    order.last_download_at = now()
    order.updated_at = order.last_download_at
    audit.record(
        db,
        audit.ACTION_ORDER_DOWNLOAD,
        actor=user,
        target_type="order",
        target_id=order.id,
        ip=audit.client_ip(request),
        detail={"work_id": work.id, "count": order.download_count},
    )
    db.commit()
    return FileResponse(
        path,
        filename=f"AI照相馆-{order.order_no or order.id}{Path(path).suffix or '.jpg'}",
        headers={"Cache-Control": "private, no-store"},
    )


# ------------------------------------------------------------------------ F33


@router.post("/{order_id}/after-sales", response_model=AfterSaleOut)
def create_after_sale(
    order_id: int,
    body: AfterSaleCreateIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """F33 提交售后：退款 / 重做 / 投诉，订单进入售后中。"""
    order = _load_own_order(db, order_id, user)
    existing = (
        db.query(AfterSale)
        .filter(AfterSale.order_id == order.id, AfterSale.status.in_(AFTER_SALE_OPEN_STATUSES))
        .first()
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="该订单已有未完成的售后工单，请等待处理")
    if order.status not in AFTER_SALE_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"当前状态「{order_status_label(order.status)}」不能发起售后",
        )

    ticket = AfterSale(
        order_id=order.id,
        user_id=user.id,
        type=body.type,
        reason=body.reason.strip(),
        status="pending",
    )
    db.add(ticket)
    db.flush()
    before = apply_transition(
        db, order, ORDER_AFTER_SALE, actor=user, action=audit.ACTION_AFTER_SALE_CREATE,
        ip=audit.client_ip(request),
        detail={"after_sale_id": ticket.id, "type": body.type},
    )
    # 记录售后前的状态，工作人员驳回或完结时据此回滚订单
    ticket.order_status_before = before
    db.commit()
    db.refresh(ticket)
    return after_sale_out(ticket, order.order_no or "", user.username)


@router.get("/{order_id}/after-sales", response_model=list[AfterSaleOut])
def order_after_sales(
    order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """F33 查看该订单的售后工单与处理进展。"""
    order = _load_own_order(db, order_id, user)
    tickets = (
        db.query(AfterSale).filter(AfterSale.order_id == order.id).order_by(AfterSale.id.desc()).all()
    )
    handlers = {
        handler.id: handler.username
        for handler in db.query(User)
        .filter(User.id.in_({item.handler_id for item in tickets if item.handler_id} or {0}))
        .all()
    }
    return [
        after_sale_out(ticket, order.order_no or "", user.username,
                       handlers.get(ticket.handler_id, ""))
        for ticket in tickets
    ]
