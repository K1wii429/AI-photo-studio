"""核心配置：集中读取项目根目录 .env（见 .env.example）。"""
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/ 目录（config.py 位于 backend/app/core/ 下，向上三级）
BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BASE_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ---- 服务 ----
    SECRET_KEY: str = "dev-only-secret-key-please-change-in-production-0123456789"
    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'app.db').as_posix()}"
    TOKEN_EXPIRE_HOURS: int = 72

    # ---- AI 引擎（F39 路由默认值：cloud | local）----
    AI_DEFAULT_ROUTE: str = "cloud"

    # 两个服务使用同一图像协议，凭据和模型配置独立。
    CLOUD_PROVIDER: Literal["dashscope", "tokendance"] = "dashscope"
    TOKENDANCE_API_KEY: str = Field(default="", repr=False)
    TOKENDANCE_IMAGE_MODEL: Literal["qwen-image-2.1-pro", "qwen-image-2.1-turbo"] = (
        "qwen-image-2.1-pro"
    )
    DASHSCOPE_API_KEY: str = Field(default="", repr=False)
    QWEN_IMAGE_EDIT_MODEL: str = "qwen-image-3.0-pro"
    QWEN_IMAGE_FALLBACK_MODEL: str = "qwen-image-2.0"
    QWEN_TEXT_TO_IMAGE_MODEL: str = "qwen-image-2.0"
    QWEN_VL_CHECK_MODEL: str = "qwen3-vl-plus"
    DASHSCOPE_BASE_URL: str = "https://dashscope.aliyuncs.com/api/v1"
    CLOUD_TIMEOUT: float = 120
    CLOUD_TASK_TIMEOUT: float = 600
    CLOUD_MAX_RETRIES: int = 2
    CLOUD_DAILY_LIMIT: int = 30
    CLOUD_QUOTA_DB: Path = BASE_DIR / "cloud_usage.db"
    TEMPLATE_DIR: Path = BASE_DIR / "template_assets"

    # ---- 本地引擎：轻量扩散模型（成员B 实现 F38 时使用）----
    LOCAL_DIFFUSION_MODEL: str = "stabilityai/sd-turbo"
    LOCAL_DIFFUSION_DEVICE: str = "cpu"  # 有独显可改 cuda
    FACE_QUALITY_MODEL: Path = BASE_DIR / "models" / "face_landmarker.task"

    # ---- 合规：原图上云前是否强制用户授权（需求文档隐私要求）----
    REQUIRE_UPLOAD_CONSENT: bool = True

    # ---- 存储目录 ----
    UPLOAD_DIR: Path = BASE_DIR / "uploads"
    OUTPUT_DIR: Path = BASE_DIR / "outputs"


settings = Settings()
settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
settings.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
