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
                      "graduation", "background"] = ""
    background: Literal["white", "blue", "red"] = "white"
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


class MattingOut(BaseModel):
    """F09 抠图结果：透明底 PNG 的 Web 路径。"""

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


class ReplaceBackgroundOut(BeautifyOut):
    pass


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
                      "graduation", "background"] = "general"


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


class OrderCreateIn(BaseModel):
    work_id: int
    amount: float = 0.0


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    work_id: int
    amount: float
    status: str


class TemplateIn(BaseModel):
    name: str
    category: str = "idphoto"
    image_path: str = ""
    prompt_hint: str = ""


class TemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    image_path: str
    prompt_hint: str
    active: bool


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


class CropIn(PhotoCheckIn):
    spec: Literal["one_inch", "two_inch", "small_two_inch", "avatar", "portrait"] = "one_inch"
