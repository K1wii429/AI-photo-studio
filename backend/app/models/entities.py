"""六张核心表（成员D：F28/F31 数据层基础，可按 ER 图继续细化）。

users / photos / tasks / works / orders / templates
对应需求文档数据需求：用户数据、原始照片、AI处理数据、作品数据、订单数据。
"""
from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..core.database import Base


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


class Order(Base):
    """F28 订单：作品 → 下单 → 支付 → 交付（成员D 的状态机）。"""

    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    work_id: Mapped[int] = mapped_column(ForeignKey("works.id"))
    amount: Mapped[float] = mapped_column(Float, default=0.0)
    # pending → paid → delivered / refunded（F33 售后扩展）
    status: Mapped[str] = mapped_column(String(20), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Template(Base):
    """F22/F32 模板与背景素材（管理员上架/下架）。"""

    __tablename__ = "templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    # category：idphoto（证件照）/ graduation（毕业照）/ career（职业照）/ portrait（写真头像）…
    category: Mapped[str] = mapped_column(String(30), index=True)
    image_path: Mapped[str] = mapped_column(String(500), default="")
    prompt_hint: Mapped[str] = mapped_column(Text, default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
