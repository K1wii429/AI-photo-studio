"""ORM 模型包：导入全部实体，保证 create_all 能建出所有表。"""
from .entities import (
    AfterSale,
    AuditLog,
    Feedback,
    Order,
    Payment,
    Photo,
    Task,
    Template,
    User,
    Work,
)

__all__ = [
    "User",
    "Photo",
    "Task",
    "Work",
    "Order",
    "Template",
    "Payment",
    "AfterSale",
    "AuditLog",
    "Feedback",
]
