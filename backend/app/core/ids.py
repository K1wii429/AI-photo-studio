"""业务单号生成（成员D：F28 订单号 / F29 支付流水号）。

单号只依赖时间戳与随机数，不查库，因此可以在 ORM 列默认值里直接使用。
格式：前缀 + YYYYMMDDHHMMSS + 4 位随机数，例如 LS202610141030120042。
"""

import secrets
from datetime import UTC, datetime


def _stamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%d%H%M%S")


def _random_suffix() -> str:
    return f"{secrets.randbelow(10_000):04d}"


def new_order_no() -> str:
    """F28 订单号。"""
    return f"LS{_stamp()}{_random_suffix()}"


def new_payment_no() -> str:
    """F29 支付流水号（本地唯一，独立于第三方交易号）。"""
    return f"PY{_stamp()}{_random_suffix()}"
