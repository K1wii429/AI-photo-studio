"""模拟在线客服与订单反馈接口（供右下角悬浮订单与客服面板使用）。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..core.deps import get_current_user, get_db, get_optional_user
from ..models import Feedback, User
from ..schemas import FeedbackCreateIn, FeedbackOut

router = APIRouter(prefix="/api/feedback", tags=["feedback"])

CATEGORY_LABELS = {
    "order": "订单与支付",
    "after_sale": "售后与重做",
    "quality": "拍照与质检",
    "suggestion": "功能建议",
}


def _build_mock_reply(category: str, content: str, order_no: str) -> str:
    text = content.strip()
    prefix = f"已关联订单 {order_no}。" if order_no else ""
    if any(k in text for k in ("支付", "扣款", "优惠", "价格", "订单")) or category == "order":
        return (
            prefix
            + "【模拟客服回复】当前站点使用模拟支付通道（channel=mock），不会发生真实扣款；"
            "满 3 份自动享 9 折并可叠加优惠码（如 WELCOME10 / STUDIO85）。如遇“待确认”流水，可在订单详情刷新或由工作人员后台核销。"
        )
    if any(k in text for k in ("退款", "重做", "售后", "投诉", "满意")) or category == "after_sale":
        return (
            prefix
            + "【模拟客服回复】已收到你的售后反馈！已支付或已交付的订单可直接在「我的订单 → 订单详情」发起退款、重做或投诉工单，"
            "我们已在后台登记此次记录并将优先跟进。"
        )
    if any(k in text for k in ("质检", "识别", "模糊", "人脸", "偏色", "抠图")) or category == "quality":
        return (
            prefix
            + "【模拟客服回复】创作工作台与人像精修已启用宽松单人质检，支持日常微笑与轻微角度；"
            "若仍提示无法识别，建议换用光线均匀、露出双眼五官的清晰照片重试。"
        )
    return (
        prefix
        + "【模拟客服回复】感谢你的宝贵反馈！你的建议已登记至工单记录，我们会持续优化 AI 照相馆的生成与精修体验。"
    )


def _to_out(item: Feedback) -> FeedbackOut:
    data = FeedbackOut.model_validate(item)
    data.category_label = CATEGORY_LABELS.get(item.category, item.category)
    return data


@router.post("", response_model=FeedbackOut)
def submit_feedback(
    body: FeedbackCreateIn,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    order_no = body.order_no.strip()[:40]
    reply = _build_mock_reply(body.category, body.content, order_no)
    fb = Feedback(
        user_id=user.id if user else None,
        category=body.category,
        order_no=order_no,
        content=body.content.strip(),
        contact=body.contact.strip(),
        reply=reply,
        status="replied",
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return _to_out(fb)


@router.get("", response_model=list[FeedbackOut])
def list_my_feedback(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = (
        db.query(Feedback)
        .filter(Feedback.user_id == user.id)
        .order_by(Feedback.id.desc())
        .limit(30)
        .all()
    )
    return [_to_out(item) for item in items]
