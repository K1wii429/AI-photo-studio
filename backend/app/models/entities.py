"""核心数据表。

users / photos / tasks / works / orders / templates —— 六张基础表。
成员D（F28–F36）新增：payments（支付流水）、after_sales（售后工单）、audit_logs（操作审计）。
对应需求文档数据需求：用户数据、原始照片、AI处理数据、作品数据、订单数据。
"""
import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..core.database import Base
from ..core.ids import new_order_no, new_payment_no


def utcnow() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    # F31 RBAC：user（普通用户）/ staff（工作人员）/ admin（管理员）
    role: Mapped[str] = mapped_column(String(20), default="user")
    # F02 个人资料（成员A 功能，合并 main 分支时并入）
    display_name: Mapped[str] = mapped_column(String(50), default="")
    email: Mapped[str] = mapped_column(String(120), default="")
    phone: Mapped[str] = mapped_column(String(24), default="")
    avatar_path: Mapped[str] = mapped_column(String(500), default="")
    creation_preferences: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # F31 账号状态：disabled 后不能登录，已签发的 token 也会被拒绝
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    photos: Mapped[list["Photo"]] = relationship(back_populates="user")


class Photo(Base):
    __tablename__ = "photos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    # 存 Web 路径（/files/uploads/xxx），由 main.py 的 StaticFiles 提供访问
    path: Mapped[str] = mapped_column(String(500))
    # 隐私合规：原图上云前授权开关（需求文档"隐私保护"条目）
    consent: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="uploaded")
    # F06/F07 质检结果与尺寸（成员A 功能，合并 main 分支时并入）
    width: Mapped[int] = mapped_column(Integer, default=0)
    height: Mapped[int] = mapped_column(Integer, default=0)
    quality: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped["User"] = relationship(back_populates="photos")


class Task(Base):
    """F39 生成任务：统一承载路线选择与状态机（成员A 编排器操作的对象）。"""

    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    photo_id: Mapped[int] = mapped_column(ForeignKey("photos.id"))
    # cloud = 千问 API（F37）| local = 本地扩散模型（F38）
    route: Mapped[str] = mapped_column(String(20), default="cloud")
    template_id: Mapped[int | None] = mapped_column(ForeignKey("templates.id"), nullable=True)
    # 恒为 dict（响应模型 TaskOut.params 依赖该不变量），缺省空字典
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    # pending → running → done / failed
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    results: Mapped[list | None] = mapped_column(JSON, nullable=True)
    # 标记该任务是否走了 mock 引擎（外部服务未接入时的演示模式，F39）
    mock: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Work(Base):
    """F26 作品（用户确认保存的成片）。"""

    __tablename__ = "works"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    task_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(100), default="未命名作品")
    image_path: Mapped[str] = mapped_column(String(500))
    category: Mapped[str] = mapped_column(String(30), default="general")
    result_index: Mapped[int] = mapped_column(Integer, default=0)
    edit_params: Mapped[dict] = mapped_column(JSON, default=dict)
    source_path: Mapped[str] = mapped_column(String(512), default="")
    source_work_id: Mapped[int | None] = mapped_column(ForeignKey("works.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # F34 生成内容审核标记：none（未送审）/ pending（待审核）/ approved / rejected
    review_status: Mapped[str] = mapped_column(String(20), default="none", index=True)
    review_note: Mapped[str] = mapped_column(Text, default="")
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Order(Base):
    """F28 订单：作品 → 下单 → 支付 → 制作 → 交付（成员D 的状态机）。

    状态见 services/order_flow.py 的 ORDER_STATUS：
    pending（待支付）→ paid（已支付）→ producing（制作中）→ delivered（已交付），
    分支状态 after_sale（售后中）、终态 refunded（已退款）/ cancelled（已取消）。
    """

    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    work_id: Mapped[int] = mapped_column(ForeignKey("works.id"))
    amount: Mapped[float] = mapped_column(Float, default=0.0)
    # pending → paid → producing → delivered / after_sale / refunded / cancelled
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # ---- F28 订单号、商品与规格 ----
    order_no: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, default=new_order_no
    )
    item_name: Mapped[str] = mapped_column(String(100), default="")
    # 规格快照：{spec, background, quantity, category, template_id, route, ...}
    spec: Mapped[dict] = mapped_column(JSON, default=dict)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    unit_price: Mapped[float] = mapped_column(Float, default=0.0)
    original_amount: Mapped[float] = mapped_column(Float, default=0.0)
    discount_amount: Mapped[float] = mapped_column(Float, default=0.0)
    coupon_code: Mapped[str] = mapped_column(String(40), default="")
    contact: Mapped[str] = mapped_column(String(120), default="")
    remark: Mapped[str] = mapped_column(Text, default="")
    # ---- F30 交付信息 ----
    delivery_path: Mapped[str] = mapped_column(String(500), default="")
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    download_count: Mapped[int] = mapped_column(Integer, default=0)
    last_download_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Payment(Base):
    """F29 支付流水：一次支付尝试一条记录，异常/待确认状态可查询与人工确认。"""

    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    payment_no: Mapped[str] = mapped_column(
        String(40), unique=True, index=True, default=new_payment_no
    )
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    # mock = 模拟支付（首期）；alipay_sandbox = 支付宝沙箱（预留）
    channel: Mapped[str] = mapped_column(String(20), default="mock")
    amount: Mapped[float] = mapped_column(Float, default=0.0)
    # created → pending → success / failed；unknown = 待确认（回调超时或金额不符）
    status: Mapped[str] = mapped_column(String(20), default="created", index=True)
    trade_no: Mapped[str] = mapped_column(String(64), default="")
    fail_reason: Mapped[str] = mapped_column(String(200), default="")
    # 第三方回调原文，便于对账与排查
    raw: Mapped[dict] = mapped_column(JSON, default=dict)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AfterSale(Base):
    """F33 售后工单：退款 / 重做 / 投诉。"""

    __tablename__ = "after_sales"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    # refund（退款）| redo（重做）| complaint（投诉）
    type: Mapped[str] = mapped_column(String(20), default="refund", index=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    # pending → processing → approved / rejected → done
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    # 发起售后前的订单状态；售后驳回/完结且不涉及退款重做时回滚到这里
    order_status_before: Mapped[str] = mapped_column(String(20), default="")
    resolution: Mapped[str] = mapped_column(Text, default="")
    handler_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Template(Base):
    """F22/F32 模板与背景素材（管理员新增/编辑/上架/下架）。"""

    __tablename__ = "templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    # category：idphoto（证件照）/ graduation（毕业照）/ career（职业照）/ portrait（写真头像）…
    category: Mapped[str] = mapped_column(String(30), index=True)
    image_path: Mapped[str] = mapped_column(String(500), default="")
    prompt_hint: Mapped[str] = mapped_column(Text, default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # ---- F32 内容管理补充字段 ----
    description: Mapped[str] = mapped_column(Text, default="")
    # 是否作为背景素材（同 category=background 的模板一起供 F10 换背景使用）
    is_background: Mapped[bool] = mapped_column(Boolean, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuditLog(Base):
    """F36 操作审计日志：关键操作与异常统一留痕。"""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # 系统自动写入的日志（如支付回调）没有操作人
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    actor_name: Mapped[str] = mapped_column(String(50), default="system")
    # order.create / order.pay / order.deliver / order.download / user.role_change …
    action: Mapped[str] = mapped_column(String(50), index=True)
    # info | warning | error —— F36 异常监控按 level 过滤
    level: Mapped[str] = mapped_column(String(10), default="info", index=True)
    target_type: Mapped[str] = mapped_column(String(30), default="")
    target_id: Mapped[str] = mapped_column(String(40), default="")
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    ip: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )


def new_feedback_no() -> str:
    return f"FB{utcnow():%Y%m%d%H%M%S}{uuid.uuid4().hex[:6].upper()}"


class Feedback(Base):
    """客服与用户反馈工单（右下角模拟客服与订单问题反馈持久化）。"""

    __tablename__ = "feedbacks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticket_no: Mapped[str] = mapped_column(
        String(40), unique=True, index=True, default=new_feedback_no
    )
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    category: Mapped[str] = mapped_column(String(24), default="order", index=True)
    order_no: Mapped[str] = mapped_column(String(40), default="")
    content: Mapped[str] = mapped_column(Text, default="")
    contact: Mapped[str] = mapped_column(String(120), default="")
    reply: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="replied")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )
