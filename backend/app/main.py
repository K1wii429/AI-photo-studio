"""AI 照相馆 API 入口。

启动：
    cd backend
    uvicorn app.main:app --reload
文档：http://127.0.0.1:8000/docs
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import models  # noqa: F401 —— 导入以注册全部 ORM 模型
from .api import api_router
from .api.assets import router as assets_router
from .core.database import Base, engine
from .core.migrations import migrate_schema

Base.metadata.create_all(bind=engine)
migrate_schema(engine)


@asynccontextmanager
async def lifespan(app):
    # BackgroundTasks 不具备重启恢复能力，将中断任务标为失败供用户重试。
    from .core.database import SessionLocal
    from .models import Task

    with SessionLocal() as db:
        db.query(Task).filter(Task.status.in_(["pending", "running"])).update(
            {"status": "failed", "error": "服务重启导致任务中断，请点击重试"},
            synchronize_session=False,
        )
        db.commit()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="AI 照相馆 API",
    version="0.1.0",
    description="AI 照相馆：照片质检、构图裁剪与双引擎任务管理",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 上传原图及结果图经过所有权校验后提供给前端。
app.include_router(assets_router)

app.include_router(api_router)


@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok", "app": "ai-photo-studio", "version": "0.1.0"}
