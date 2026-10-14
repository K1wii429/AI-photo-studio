"""F28–F33 订单 / 支付 / 交付 / 售后 的状态机、状态文案与序列化（成员D）。

用户侧 `api/orders.py` 与后台侧 `api/admin.py` 共用这里的规则与迁移函数，
避免两处各写一套状态判断导致线上不一致。
"""

from datetime import UTC, datetime

from fastapi import HTTPException

from ..models import AfterSale, Order, Payment, User
from ..schemas import AfterSaleOut, OrderOut, PaymentOut
from . import audit

# ------------------------------------------------------------------ F28 订单状态

ORDER_PENDING = "pending"
ORDER_PAID = "paid"
ORDER_PRODUCING = "producing"
ORDER_DELIVERED = "delivered"
ORDER_AFTER_SALE = "after_sale"
ORDER_REFUNDED = "refunded"
ORDER_CANCELLED = "cancelled"

# 需求文档口径：待支付 / 已支付 / 制作中 / 已交付 / 售后（+ 退款、取消两个收尾态）
ORDER_STATUS_LABELS = {
    ORDER_PENDING: "待支付",
    ORDER_PAID: "已支付",
    ORDER_PRODUCING: "制作中",
    ORDER_DELIVERED: "已交付",
    ORDER_AFTER_SALE: "售后中",
    ORDER_REFUNDED: "已退款",
    ORDER_CANCELLED: "已取消",
}

# 允许的状态迁移；终态不可再变
ORDER_TRANSITIONS = {
    ORDER_PENDING: (ORDER_PAID, ORDER_CANCELLED),
    ORDER_PAID: (ORDER_PRODUCING, ORDER_DELIVERED, ORDER_AFTER_SALE, ORDER_REFUNDED),
    ORDER_PRODUCING: (ORDER_DELIVERED, ORDER_AFTER_SALE),
    ORDER_DELIVERED: (ORDER_AFTER_SALE,),
    # 售后结束后：重做→制作中、恢复→已交付/已支付、退款→已退款
    ORDER_AFTER_SALE: (ORDER_DELIVERED, ORDER_PAID, ORDER_PRODUCING, ORDER_REFUNDED),
    ORDER_REFUNDED: (),
    ORDER_CANCELLED: (),
}

# 支付成功后可交付/可下载的状态
DELIVERABLE_STATUSES = frozenset({ORDER_PAID, ORDER_PRODUCING, ORDER_DELIVERED})
# 可以发起售后的状态
AFTER_SALE_STATUSES = frozenset({ORDER_PAID, ORDER_PRODUCING, ORDER_DELIVERED})


def order_status_label(status: str) -> str:
    return ORDER_STATUS_LABELS.get(status, status)


def can_transition(current: str, target: str) -> bool:
    return target in ORDER_TRANSITIONS.get(current, ())


def assert_transition(current: str, target: str) -> None:
    """非法迁移抛 ValueError，由路由转成 400 并给出中文原因。"""
    if not can_transition(current, target):
        raise ValueError(
            f"订单状态不能从「{order_status_label(current)}」变更为「{order_status_label(target)}」"
        )


def now() -> datetime:
    return datetime.now(UTC)


def apply_transition(
    db,
    order: Order,
    target: str,
    *,
    actor: User | None,
    action: str = audit.ACTION_ORDER_STATUS,
    ip: str = "",
    detail: dict | None = None,
) -> str:
    """按状态机迁移订单状态并写审计日志，返回迁移前的状态。

    非法迁移转成 400；日志只加入当前事务，由调用方一起 commit。
    """
    try:
        assert_transition(order.status, target)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from None
    previous = order.status
    order.status = target
    order.updated_at = now()
    audit.record(
        db,
        action,
        actor=actor,
        target_type="order",
        target_id=order.id,
        ip=ip,
        detail={"from": previous, "to": target, **(detail or {})},
    )
    return previous


# ------------------------------------------------------------------ F29 支付状态

PAYMENT_CREATED = "created"
PAYMENT_PENDING = "pending"
PAYMENT_SUCCESS = "success"
PAYMENT_FAILED = "failed"
PAYMENT_UNKNOWN = "unknown"

PAYMENT_STATUS_LABELS = {
    PAYMENT_CREATED: "已创建",
    PAYMENT_PENDING: "支付中",
    PAYMENT_SUCCESS: "支付成功",
    PAYMENT_FAILED: "支付失败",
    PAYMENT_UNKNOWN: "待确认",
}

# 需要人工确认（异常）的状态
PAYMENT_NEEDS_CONFIRM = frozenset({PAYMENT_PENDING, PAYMENT_UNKNOWN})


def payment_status_label(status: str) -> str:
    return PAYMENT_STATUS_LABELS.get(status, status)


# ------------------------------------------------------------------ F33 售后

AFTER_SALE_TYPES = {"refund": "退款", "redo": "重做", "complaint": "投诉"}
AFTER_SALE_STATUS_LABELS = {
    "pending": "待处理",
    "processing": "处理中",
    "approved": "已通过",
    "rejected": "已驳回",
    "done": "已完成",
}
# 一个订单同时只允许存在一个未结工单
AFTER_SALE_OPEN_STATUSES = ("pending", "processing")


def after_sale_type_label(kind: str) -> str:
    return AFTER_SALE_TYPES.get(kind, kind)


def after_sale_status_label(status: str) -> str:
    return AFTER_SALE_STATUS_LABELS.get(status, status)


# ------------------------------------------------------------------ F31 角色

ROLE_LABELS = {"user": "普通用户", "staff": "工作人员", "admin": "管理员"}
ROLES = ("user", "staff", "admin")


def role_label(role: str) -> str:
    return ROLE_LABELS.get(role, role)


# ------------------------------------------------------------------ F34 内容审核

REVIEW_STATUS_LABELS = {
    "none": "未送审",
    "pending": "待审核",
    "approved": "已通过",
    "rejected": "已驳回",
}


def review_status_label(status: str) -> str:
    return REVIEW_STATUS_LABELS.get(status, status)


# ------------------------------------------------------------------ 首期模拟定价

# 外部支付未接入，订单金额按作品类别与证件规格计算；前端可显式传金额覆盖。
BASE_PRICE = {
    "idphoto": 19.9,
    "professional": 39.9,
    "portrait": 49.9,
    "avatar": 29.9,
    "graduation": 59.9,
    "background": 9.9,
    "general": 29.9,
}
SPEC_SURCHARGE = {
    "one_inch": 0.0,
    "two_inch": 5.0,
    "small_two_inch": 5.0,
    "avatar": 0.0,
    "portrait": 10.0,
}
DEFAULT_ITEM_NAME = {
    "idphoto": "证件照精修",
    "professional": "职业形象照",
    "portrait": "个人写真",
    "avatar": "头像定制",
    "graduation": "毕业纪念照",
    "background": "背景替换",
    "general": "AI 照相馆成片",
}


def quote_unit_price(category: str, spec: str | None) -> float:
    """F28 首期定价：类别基础价 + 规格加价。"""
    base = BASE_PRICE.get(category, BASE_PRICE["general"])
    return round(base + SPEC_SURCHARGE.get(spec or "", 0.0), 2)


def default_item_name(category: str) -> str:
    return DEFAULT_ITEM_NAME.get(category, DEFAULT_ITEM_NAME["general"])


# ------------------------------------------------------------------ 序列化


def order_out(order: Order) -> OrderOut:
    """补齐状态文案与前端按钮可用性标记。"""
    data = OrderOut.model_validate(order)
    data.spec = order.spec if isinstance(order.spec, dict) else {}
    data.status_label = order_status_label(order.status)
    data.can_pay = order.status == ORDER_PENDING
    data.can_cancel = order.status == ORDER_PENDING
    data.can_deliver = order.status in DELIVERABLE_STATUSES
    data.can_download = order.status in DELIVERABLE_STATUSES
    data.can_after_sale = order.status in AFTER_SALE_STATUSES
    return data


def payment_out(payment: Payment, order_no: str = "") -> PaymentOut:
    data = PaymentOut.model_validate(payment)
    data.order_no = order_no or ""
    data.status_label = payment_status_label(payment.status)
    data.can_confirm = payment.status in PAYMENT_NEEDS_CONFIRM
    return data


def after_sale_out(
    ticket: AfterSale,
    order_no: str = "",
    username: str = "",
    handler_name: str = "",
) -> AfterSaleOut:
    data = AfterSaleOut.model_validate(ticket)
    data.order_no = order_no
    data.username = username
    data.handler_name = handler_name
    data.type_label = after_sale_type_label(ticket.type)
    data.status_label = after_sale_status_label(ticket.status)
    return data
