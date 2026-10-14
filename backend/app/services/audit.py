"""F36 操作审计日志与异常留痕（成员D）。

关键操作统一经过 record() 落库，后台可按 action / level / 操作人 / 时间过滤。
record() 只把日志加入当前事务并 flush，不单独 commit —— 由调用方连同业务改动一次提交，
保证"业务成功但日志丢失"这种情况不会出现。
"""

from ..models import AuditLog, User

# 订单 / 支付 / 交付
ACTION_ORDER_CREATE = "order.create"
ACTION_ORDER_CANCEL = "order.cancel"
ACTION_ORDER_STATUS = "order.status_change"
ACTION_ORDER_PAY = "order.pay"
ACTION_ORDER_PAY_FAILED = "order.pay_failed"
ACTION_ORDER_DELIVER = "order.deliver"
ACTION_ORDER_DOWNLOAD = "order.download"
# 售后
ACTION_AFTER_SALE_CREATE = "after_sale.create"
ACTION_AFTER_SALE_HANDLE = "after_sale.handle"
# 后台管理
ACTION_USER_UPDATE = "user.update"
ACTION_USER_ROLE = "user.role_change"
ACTION_USER_ACTIVE = "user.active_change"
ACTION_TEMPLATE_CREATE = "template.create"
ACTION_TEMPLATE_UPDATE = "template.update"
ACTION_TEMPLATE_DELETE = "template.delete"
ACTION_TEMPLATE_TOGGLE = "template.toggle"
ACTION_TEMPLATE_UPLOAD = "template.upload"
# 内容审核
ACTION_WORK_REVIEW = "work.review"

LEVEL_INFO = "info"
LEVEL_WARNING = "warning"
LEVEL_ERROR = "error"


def client_ip(request) -> str:
    """取真实来源 IP，兼容反向代理的 X-Forwarded-For。"""
    if request is None:
        return ""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    client = getattr(request, "client", None)
    return (client.host if client else "")[:64]


def record(
    db,
    action: str,
    *,
    actor: User | None = None,
    level: str = LEVEL_INFO,
    target_type: str = "",
    target_id: object = "",
    detail: dict | None = None,
    ip: str = "",
) -> AuditLog:
    """写一条审计日志（不 commit）。

    actor=None 表示系统自身触发的动作（例如支付回调），操作人记为 system。
    """
    entry = AuditLog(
        actor_id=actor.id if actor is not None else None,
        actor_name=actor.username if actor is not None else "system",
        action=action,
        level=level,
        target_type=target_type,
        target_id=str(target_id),
        detail=detail or {},
        ip=ip,
    )
    db.add(entry)
    db.flush()
    return entry
