"""Pydantic 请求/响应模型（全部 API 的数据契约，第 1 周冻结 v1）。"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=6, max_length=64)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    role: str
    display_name: str = ""
    email: str = ""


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


class TaskParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    instruction: str = Field(default="", max_length=2000)
    spec: Literal["one_inch", "two_inch", "avatar", "portrait"] | None = None
    category: str = Field(default="", max_length=50)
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


class WorkCreateIn(BaseModel):
    task_id: int
    title: str = "未命名作品"


class WorkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    image_path: str
    task_id: int | None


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
    display_name: str = Field(default="", max_length=50)
    email: str = Field(default="", max_length=120, pattern=r"^$|^[^\s@]+@[^\s@]+\.[^\s@]+$")


class PhotoCheckIn(BaseModel):
    photo_id: int = Field(gt=0)


class CropIn(PhotoCheckIn):
    spec: Literal["one_inch", "two_inch", "avatar", "portrait"] = "one_inch"
