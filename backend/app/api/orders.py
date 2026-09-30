"""F28 订单 / F29 支付 / F30 交付（成员D 的主战场）。

当前为模拟支付（分工表约定：外部服务未接入时在验收中注明模拟方式）。
TODO(成员D)：接入支付宝沙箱——预下单 → 跳转支付 → 异步回调验签 → 更新状态。
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..core.deps import get_current_user, get_db
from ..models import Order, User, Work
from ..schemas import OrderCreateIn, OrderOut

router = APIRouter(prefix="/api/orders", tags=["orders"])


def _get_own_order(db: Session, user: User, order_id: int) -> Order:
    order = db.get(Order, order_id)
    if order is None or order.user_id != user.id:
        raise HTTPException(status_code=404, detail="订单不存在")
    return order


@router.post("", response_model=OrderOut)
def create_order(
    body: OrderCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """F28 创建订单：指定作品与金额，初始 pending。"""
    work = db.get(Work, body.work_id)
    if work is None or work.user_id != user.id:
        raise HTTPException(status_code=404, detail="作品不存在")
    order = Order(user_id=user.id, work_id=work.id, amount=body.amount)
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


@router.get("", response_model=list[OrderOut])
def my_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(Order).filter(Order.user_id == user.id).order_by(Order.id.desc()).all()


@router.post("/{order_id}/pay", response_model=OrderOut)
def pay(
    order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """F29 支付（模拟）：直接置为 paid。TODO(成员D)：换成支付宝沙箱回调。"""
    order = _get_own_order(db, user, order_id)
    if order.status != "pending":
        raise HTTPException(status_code=400, detail=f"当前状态 {order.status} 不可支付")
    order.status = "paid"
    db.commit()
    return order


@router.post("/{order_id}/deliver")
def deliver(
    order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """F30 电子交付：支付完成后返回成片下载地址。"""
    order = _get_own_order(db, user, order_id)
    if order.status != "paid":
        raise HTTPException(status_code=400, detail="订单未支付，无法交付")
    order.status = "delivered"
    db.commit()
    work = db.get(Work, order.work_id)
    return {"order_id": order.id, "status": order.status, "download_url": work.image_path}
