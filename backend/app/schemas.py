"""Pydantic 请求/响应模型（全部 API 的数据契约，第 1 周冻结 v1）。"""

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

EMAIL_PATTERN = r"[^\s@]+@[^\s@]+\.[^\s@]+"
PHONE_PATTERN = r"\+?[0-9]{6,20}"


def normalize_identity(value: str) -> str:
    """Keep ordinary usernames intact and canonicalize contact identifiers."""
    value = value.strip()
    if re.fullmatch(EMAIL_PATTERN, value):
        return value.lower()
    if re.fullmatch(r"\+?[0-9][0-9 -]{5,}", value):
        phone = value.replace(" ", "").replace("-", "")
        if not re.fullmatch(PHONE_PATTERN, phone):
            raise ValueError("手机号需包含 6–20 位数字")
        return phone
    return value


class RegisterIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=6, max_length=64)

    @field_validator("username", mode="before")
    @classmethod
    def trim_username(cls, value):
        return normalize_identity(value) if isinstance(value, str) else value

    @field_validator("username")
    @classmethod
    def no_username_whitespace(cls, value):
        if any(character.isspace() for character in value):
            raise ValueError("用户名不能包含空格")
        return value


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class CreationPreferences(BaseModel):
    model_config = ConfigDict(extra="forbid")
    route: Literal["cloud", "local"] = "cloud"
    category: Literal["general", "idphoto", "professional", "portrait", "avatar", "graduation"] = "general"
    spec: Literal["one_inch", "two_inch", "small_two_inch", "avatar", "portrait"] = "one_inch"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    role: str
    display_name: str = ""
    email: str = ""
    phone: str = ""
    avatar_path: str = ""
    creation_preferences: CreationPreferences = Field(default_factory=CreationPreferences)


class PhotoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    path: str
    consent: bool
    status: str
    width: int
    height: int
    quality: dict | None = None


class QualityOut(BaseModel):
    """F06/F07 质检结果。passed=False 时 issues 说明不合格原因。"""

    passed: bool
    face_count: int = 0
    issues: list[str] = Field(default_factory=list)
    faces: list[dict[str, int]] = Field(default_factory=list)
    metrics: dict[str, float] = Field(default_factory=dict)
    method: str = "opencv"
    mock: bool = False
    landmarks: list[dict] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    capabilities: dict[str, bool] = Field(default_factory=dict)


class TaskParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    instruction: str = Field(default="", max_length=2000)
    spec: Literal["one_inch", "two_inch", "small_two_inch", "avatar", "portrait"] | None = None
    category: Literal["", "general", "idphoto", "professional", "portrait", "avatar",
                      "graduation", "children", "background"] = ""
    guardian_consent: bool = False
    background: Literal["white", "blue", "red"] = "white"
    outfit: Literal["original", "white_shirt", "dark_suit"] = "original"
    strength: float | None = Field(default=None, ge=0, le=1)
    n: int = Field(default=1, ge=1, le=4)


class TaskCreateIn(BaseModel):
    photo_id: int = Field(gt=0)
    route: Literal["cloud", "local"] | None = None  # cloud | local，缺省用配置默认
    template_id: int | None = Field(default=None, gt=0)
    params: TaskParams = Field(default_factory=TaskParams)


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    route: str
    status: str
    progress: int
    error: str | None = None
    results: list | None = None
    mock: bool = False
    photo_id: int
    template_id: int | None = None
    params: dict = Field(default_factory=dict)


class MattingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    photo_id: int = Field(gt=0)
    hair_refine: bool = False


class MattingOut(BaseModel):
    """F09/F14 抠图结果：透明底 PNG 的 Web 路径。"""

    image_path: str
    mock: bool = False
    processed_id: int


class BeautifyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    photo_id: int = Field(gt=0)
    smooth: int = Field(default=4, ge=0, le=10)
    brightness: int = Field(default=0, ge=-100, le=100)
    contrast: int = Field(default=0, ge=-100, le=100)
    whiten: int = Field(default=0, ge=0, le=10)
    highlights: int = Field(default=0, ge=-100, le=100)
    shadows: int = Field(default=0, ge=-100, le=100)
    warmth: int = Field(default=0, ge=-100, le=100)
    saturation: int = Field(default=0, ge=-100, le=100)
    sharpness: int = Field(default=0, ge=0, le=10)


class BeautifyOut(BaseModel):
    image_path: str
    mock: bool = False
    processed_id: int


class ReplaceBackgroundIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    photo_id: int = Field(gt=0)
    color: Literal["white", "blue", "red", "gray", "gradient"] = "white"
    template_id: int | None = Field(default=None, gt=0)
    tone_match: float = Field(default=0.7, ge=0, le=1, allow_inf_nan=False)
    shadow: bool = True
    hair_refine: bool = False


class ReplaceBackgroundOut(BeautifyOut):
    pass


class RetouchFeaturesIn(BaseModel):
    """F12 五官精修参数（各项 0–100）。"""

    model_config = ConfigDict(extra="forbid")
    photo_id: int = Field(gt=0)
    eye_enlarge: int = Field(default=0, ge=0, le=100)
    face_slim: int = Field(default=0, ge=0, le=100)
    eye_brighten: int = Field(default=0, ge=0, le=100)
    lip_enhance: int = Field(default=0, ge=0, le=100)
    nose_refine: int = Field(default=0, ge=0, le=100)


class RetouchFeaturesOut(BeautifyOut):
    applied: dict[str, int] = Field(default_factory=dict)


class PoseOptimizeIn(BaseModel):
    """F16 姿态智能优化参数。"""

    model_config = ConfigDict(extra="forbid")
    photo_id: int = Field(gt=0)
    auto_level: bool = True
    center_face: bool = True
    angle_override: float | None = Field(default=None, ge=-15, le=15, allow_inf_nan=False)


class PoseOptimizeOut(BeautifyOut):
    roll_before: float = 0.0
    applied_angle: float = 0.0


class StyleTransferIn(BaseModel):
    """F21 本地艺术风格迁移参数。"""

    model_config = ConfigDict(extra="forbid")
    photo_id: int = Field(gt=0)
    style: Literal[
        "film_warm", "studio_bw", "oil_paint", "watercolor", "new_chinese", "cyber_neon"
    ] = "film_warm"
    intensity: float = Field(default=0.75, ge=0, le=1, allow_inf_nan=False)


class StyleTransferOut(BeautifyOut):
    style: str = "film_warm"
    intensity: float = 0.75


class OutfitReplaceIn(BaseModel):
    """F15 AI 服装替换独立任务入参。"""

    model_config = ConfigDict(extra="forbid")
    photo_id: int = Field(gt=0)
    outfit_preset: Literal[
        "business_suit", "white_shirt", "academic_gown", "new_chinese", "casual_knit"
    ] = "business_suit"
    route: Literal["cloud", "local"] | None = None
    custom_note: str = Field(default="", max_length=500)
    n: int = Field(default=1, ge=1, le=4)


class BlemishSpot(BaseModel):
    model_config = ConfigDict(extra="forbid")
    x: float = Field(ge=0, le=1, allow_inf_nan=False)
    y: float = Field(ge=0, le=1, allow_inf_nan=False)
    radius: float = Field(default=0.02, ge=0.004, le=0.08, allow_inf_nan=False)


class BlemishHealIn(BaseModel):
    """F44 局部修瑕入参。"""

    model_config = ConfigDict(extra="forbid")
    photo_id: int = Field(gt=0)
    spots: list[BlemishSpot] = Field(min_length=1, max_length=30)


class BlemishHealOut(BeautifyOut):
    spot_count: int = 0


class LocalPreviewIn(BaseModel):
    """本地精修实验室统一实时预览入参（内存中渲染，不写库不落盘）。"""

    model_config = ConfigDict(extra="forbid")
    photo_id: int = Field(gt=0)
    mode: Literal["beautify", "retouch", "heal", "pose", "style", "matting", "background"]
    params: dict = Field(default_factory=dict)


class PurposeValidateIn(BaseModel):
    """F43 用途规则校验入参。"""

    model_config = ConfigDict(extra="forbid")
    photo_id: int = Field(gt=0)
    purpose: Literal[
        "general_one_inch", "cet_exam", "civil_service", "passport_visa", "social_avatar"
    ] = "general_one_inch"


class PurposeCheckItem(BaseModel):
    item: str
    passed: bool
    expected: str
    actual: str
    message: str


class PurposeValidateOut(BaseModel):
    passed: bool
    purpose: str
    rule: dict
    checks: list[PurposeCheckItem] = Field(default_factory=list)
    disclaimer: str


class BatchExportIn(BaseModel):
    """F45 批量排版与多规格导出入参。"""

    model_config = ConfigDict(extra="forbid")
    photo_id: int = Field(gt=0)
    specs: list[Literal["one_inch", "two_inch", "small_two_inch"]] = Field(
        default_factory=lambda: ["one_inch", "two_inch"], min_length=1, max_length=3
    )
    backgrounds: list[Literal["white", "blue", "red"]] = Field(
        default_factory=lambda: ["white", "blue"], min_length=1, max_length=3
    )
    sheets: list[Literal["five_inch", "six_inch", "a4"]] = Field(
        default_factory=lambda: ["six_inch"], max_length=3
    )
    hair_refine: bool = True


class LocalWorkCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    processed_id: int = Field(gt=0)
    title: str = Field(default="未命名作品", min_length=1, max_length=100)


class WorkCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task_id: int = Field(gt=0)
    title: str = Field(default="未命名作品", min_length=1, max_length=100)
    result_index: int = Field(default=0, ge=0)


class WorkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    image_path: str
    task_id: int | None
    category: str = "general"
    result_index: int = 0
    edit_params: dict = Field(default_factory=dict)
    source_path: str = ""
    source_work_id: int | None = None
    created_at: datetime | None = None


class WorkUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=100)
    category: Literal["general", "idphoto", "professional", "portrait", "avatar",
                      "graduation", "children", "background"] = "general"


class EditParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    brightness: float = Field(default=1, ge=0.5, le=1.5, allow_inf_nan=False)
    contrast: float = Field(default=1, ge=0.5, le=1.5, allow_inf_nan=False)
    beauty: float = Field(default=0, ge=0, le=1, allow_inf_nan=False)
    background: Literal['original', 'white', 'blue', 'red'] = 'original'
    crop_left: float = Field(default=0, ge=0, le=0.45, allow_inf_nan=False)
    crop_top: float = Field(default=0, ge=0, le=0.45, allow_inf_nan=False)
    crop_right: float = Field(default=0, ge=0, le=0.45, allow_inf_nan=False)
    crop_bottom: float = Field(default=0, ge=0, le=0.45, allow_inf_nan=False)


# ---------------------------------------------------------------- F28 订单


class OrderSpecIn(BaseModel):
    """订单规格快照：与任务参数对齐，保证作品/路线/关键参数能关联到订单。"""

    model_config = ConfigDict(extra="forbid")

    spec: Literal["one_inch", "two_inch", "small_two_inch", "avatar", "portrait"] | None = None
    background: Literal["white", "blue", "red", "original"] = "white"
    category: Literal["", "general", "idphoto", "professional", "portrait", "avatar",
                      "graduation", "children", "background"] = ""
    template_id: int | None = Field(default=None, gt=0)
    route: Literal["cloud", "local"] | None = None
    note: str = Field(default="", max_length=200)


class OrderCreateIn(BaseModel):
    """F28 下单入参；amount / unit_price 缺省时按 order_flow 的价格表计算。"""

    model_config = ConfigDict(extra="forbid")

    work_id: int = Field(gt=0)
    item_name: str = Field(default="", max_length=100)
    quantity: int = Field(default=1, ge=1, le=99)
    unit_price: float | None = Field(default=None, ge=0, le=100000, allow_inf_nan=False)
    amount: float | None = Field(default=None, ge=0, le=100000, allow_inf_nan=False)
    spec: OrderSpecIn = Field(default_factory=OrderSpecIn)
    coupon_code: str = Field(default="", max_length=40)
    contact: str = Field(default="", max_length=120)
    remark: str = Field(default="", max_length=500)


class OrderQuoteIn(BaseModel):
    """F29 订单价格与优惠活动试算入参。"""

    model_config = ConfigDict(extra="forbid")
    work_id: int = Field(gt=0)
    quantity: int = Field(default=1, ge=1, le=99)
    spec: OrderSpecIn = Field(default_factory=OrderSpecIn)
    coupon_code: str = Field(default="", max_length=40)


class OrderQuoteOut(BaseModel):
    unit_price: float
    quantity: int
    original_amount: float
    discount_amount: float
    final_amount: float
    coupon_code: str = ""
    discount_detail: str = ""
    available_coupons: list[dict] = Field(default_factory=list)


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_no: str
    user_id: int
    work_id: int
    item_name: str
    quantity: int
    unit_price: float
    original_amount: float = 0.0
    discount_amount: float = 0.0
    coupon_code: str = ""
    amount: float
    status: str
    status_label: str = ""
    spec: dict = Field(default_factory=dict)
    contact: str = ""
    remark: str = ""
    delivery_path: str = ""
    delivered_at: datetime | None = None
    download_count: int = 0
    last_download_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    # 以下由服务端按状态机推导，前端据此决定按钮可用性
    can_pay: bool = False
    can_cancel: bool = False
    can_deliver: bool = False
    can_download: bool = False
    can_after_sale: bool = False

    @field_validator("order_no", "item_name", "contact", "remark", "coupon_code", mode="before")
    @classmethod
    def _blank_to_empty(cls, value: object) -> str:
        """历史库迁移出的列可能是 NULL，统一折叠成空串而不是 500。"""
        return value if isinstance(value, str) else ""


class OrderDetailOut(OrderOut):
    """F28/F29/F33 订单详情：内嵌支付流水与售后工单。"""

    work_title: str = ""
    work_image_path: str = ""
    payments: list["PaymentOut"] = Field(default_factory=list)
    after_sales: list["AfterSaleOut"] = Field(default_factory=list)


class OrderStatusIn(BaseModel):
    """后台手工推进订单状态（制作/交付/退款等），仍受状态机约束。"""

    model_config = ConfigDict(extra="forbid")

    status: Literal["paid", "producing", "delivered", "after_sale", "refunded", "cancelled"]
    note: str = Field(default="", max_length=500)


# ---------------------------------------------------------------- F29 支付


class PayIn(BaseModel):
    """F29 提交支付。

    channel=mock（首期模拟支付，验收需注明模拟方式）：outcome 用来演示
    成功 / 失败 / 待确认三种结果，前端可据此验证"异常或待确认状态可以查询"。
    channel=alipay_sandbox 为预留通道，未配置商户参数时返回 503。
    """

    model_config = ConfigDict(extra="forbid")

    channel: Literal["mock", "alipay_sandbox"] = "mock"
    outcome: Literal["success", "failed", "unknown"] = "success"


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    payment_no: str
    order_id: int
    order_no: str = ""
    user_id: int
    channel: str
    amount: float
    status: str
    status_label: str = ""
    trade_no: str = ""
    fail_reason: str = ""
    paid_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    # 待确认（unknown）的流水允许人工确认
    can_confirm: bool = False

    @field_validator("payment_no", "order_no", "trade_no", "fail_reason", mode="before")
    @classmethod
    def _blank_to_empty(cls, value: object) -> str:
        return value if isinstance(value, str) else ""


class PaymentConfirmIn(BaseModel):
    """F29 人工确认待确认流水（对账/回调补发场景）。"""

    model_config = ConfigDict(extra="forbid")

    status: Literal["success", "failed"] = "success"
    trade_no: str = Field(default="", max_length=64)
    note: str = Field(default="", max_length=200)


class PaymentPageOut(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[PaymentOut] = Field(default_factory=list)


# ---------------------------------------------------------------- F30 交付


class DeliveryOut(BaseModel):
    """F30 电子交付：支付完成后可交付，并支持从订单历史再次下载。"""

    order_id: int
    order_no: str
    status: str
    status_label: str
    work_id: int
    work_title: str = ""
    image_path: str = ""
    delivered_at: datetime | None = None
    download_count: int = 0
    last_download_at: datetime | None = None
    download_url: str = ""
    available: bool = False
    reason: str = ""


# ---------------------------------------------------------------- F32 模板与内容管理


class TemplateIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    category: str = Field(default="idphoto", max_length=30)
    image_path: str = Field(default="", max_length=500)
    prompt_hint: str = Field(default="", max_length=2000)
    description: str = Field(default="", max_length=1000)
    is_background: bool = False
    sort_order: int = Field(default=0, ge=-9999, le=9999)
    active: bool = True


class TemplateUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=100)
    category: str | None = Field(default=None, max_length=30)
    image_path: str | None = Field(default=None, max_length=500)
    prompt_hint: str | None = Field(default=None, max_length=2000)
    description: str | None = Field(default=None, max_length=1000)
    is_background: bool | None = None
    sort_order: int | None = Field(default=None, ge=-9999, le=9999)
    active: bool | None = None


class TemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    image_path: str
    prompt_hint: str
    active: bool
    description: str = ""
    is_background: bool = False
    sort_order: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ProfileIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str = Field(default="", max_length=50)
    email: str = Field(default="", max_length=120, pattern=r"^$|^[^\s@]+@[^\s@]+\.[^\s@]+$")
    phone: str = Field(default="", max_length=24, pattern=r"^$|^\+?[0-9]{6,20}$")
    creation_preferences: CreationPreferences = Field(default_factory=CreationPreferences)

    @field_validator("display_name", "email", mode="before")
    @classmethod
    def trim_profile(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("phone", mode="before")
    @classmethod
    def canonical_phone(cls, value):
        return value.strip().replace(" ", "").replace("-", "") if isinstance(value, str) else value


class PhotoCheckIn(BaseModel):
    photo_id: int = Field(gt=0)
    mode: Literal["strict", "creative"] = "strict"


class CropIn(PhotoCheckIn):
    spec: Literal["one_inch", "two_inch", "small_two_inch", "avatar", "portrait"] = "one_inch"


# ---------------------------------------------------------------- F31 用户与权限


class AdminUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    role: str
    role_label: str = ""
    display_name: str = ""
    email: str = ""
    active: bool = True
    created_at: datetime | None = None
    order_count: int = 0
    work_count: int = 0


class AdminUserUpdateIn(BaseModel):
    """F31 角色调整 / 启停账号。字段缺省表示不改动。"""

    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "staff", "admin"] | None = None
    active: bool | None = None
    display_name: str | None = Field(default=None, max_length=50)
    email: str | None = Field(default=None, max_length=120)


class AdminUserPageOut(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[AdminUserOut] = Field(default_factory=list)


# ---------------------------------------------------------------- F33 售后


class AfterSaleCreateIn(BaseModel):
    """F33 用户提交售后：退款 / 重做 / 投诉。"""

    model_config = ConfigDict(extra="forbid")

    type: Literal["refund", "redo", "complaint"] = "refund"
    reason: str = Field(min_length=2, max_length=1000)


class AfterSaleHandleIn(BaseModel):
    """F33 工作人员处理售后工单。"""

    model_config = ConfigDict(extra="forbid")

    status: Literal["processing", "approved", "rejected", "done"]
    resolution: str = Field(default="", max_length=1000)


class AfterSaleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    order_no: str = ""
    user_id: int
    username: str = ""
    type: str
    type_label: str = ""
    reason: str
    status: str
    status_label: str = ""
    resolution: str = ""
    handler_id: int | None = None
    handler_name: str = ""
    created_at: datetime | None = None
    updated_at: datetime | None = None
    resolved_at: datetime | None = None


class AfterSalePageOut(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[AfterSaleOut] = Field(default_factory=list)


# ---------------------------------------------------------------- F34 内容审核


class WorkReviewIn(BaseModel):
    """F34 生成内容审核标记。"""

    model_config = ConfigDict(extra="forbid")

    status: Literal["none", "pending", "approved", "rejected"]
    note: str = Field(default="", max_length=500)


class WorkReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    user_id: int
    username: str = ""
    category: str
    image_path: str
    review_status: str
    review_status_label: str = ""
    review_note: str = ""
    reviewed_by: int | None = None
    reviewed_at: datetime | None = None
    created_at: datetime | None = None


class WorkReviewPageOut(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[WorkReviewOut] = Field(default_factory=list)


# ---------------------------------------------------------------- F35 运营统计


class RevenuePoint(BaseModel):
    date: str
    orders: int = 0
    amount: float = 0.0


class StatsOverviewOut(BaseModel):
    """F35 运营统计看板：用户、订单、作品等汇总。"""

    generated_at: datetime
    user_total: int = 0
    user_by_role: dict[str, int] = Field(default_factory=dict)
    user_active: int = 0
    user_disabled: int = 0
    photo_total: int = 0
    photo_by_status: dict[str, int] = Field(default_factory=dict)
    task_total: int = 0
    task_by_status: dict[str, int] = Field(default_factory=dict)
    task_failed: int = 0
    work_total: int = 0
    work_by_category: dict[str, int] = Field(default_factory=dict)
    work_by_review: dict[str, int] = Field(default_factory=dict)
    order_total: int = 0
    order_by_status: dict[str, int] = Field(default_factory=dict)
    order_paid: int = 0
    order_delivered: int = 0
    revenue: float = 0.0
    refunded_amount: float = 0.0
    payment_total: int = 0
    payment_by_status: dict[str, int] = Field(default_factory=dict)
    after_sale_total: int = 0
    after_sale_by_status: dict[str, int] = Field(default_factory=dict)
    after_sale_pending: int = 0
    trend: list[RevenuePoint] = Field(default_factory=list)


# ---------------------------------------------------------------- F36 日志监控


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_id: int | None = None
    actor_name: str = "system"
    action: str
    level: str = "info"
    target_type: str = ""
    target_id: str = ""
    detail: dict = Field(default_factory=dict)
    ip: str = ""
    created_at: datetime | None = None


class AuditLogPageOut(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[AuditLogOut] = Field(default_factory=list)


class MonitorOut(BaseModel):
    """F36 异常监控摘要。"""

    generated_at: datetime
    failed_tasks: int = 0
    pending_payments: int = 0
    unknown_payments: int = 0
    pending_after_sales: int = 0
    rejected_works: int = 0
    stale_pending_orders: int = 0
    recent_errors: list[AuditLogOut] = Field(default_factory=list)


class FeedbackCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category: Literal["order", "after_sale", "quality", "suggestion"] = "order"
    order_no: str = Field(default="", max_length=40)
    content: str = Field(min_length=2, max_length=1000)
    contact: str = Field(default="", max_length=120)


class FeedbackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_no: str
    category: str
    category_label: str = ""
    order_no: str = ""
    content: str
    contact: str = ""
    reply: str
    status: str
    created_at: datetime | None = None


# 前向引用（订单详情内嵌支付流水与售后工单）在全部类定义完成后解析
OrderDetailOut.model_rebuild()
