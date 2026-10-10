"""AI 照相馆 API 入口。

启动：
    cd backend
    uvicorn app.main:app --reload
文档：http://127.0.0.1:8000/docs
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import models  # noqa: F401 —— 导入以注册全部 ORM 模型
from .api import api_router
from .core.config import settings
from .core.database import Base, engine

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="AI 照相馆 API",
    version="0.1.0",
    description="课程项目骨架：双引擎（千问 API / 本地扩散模型）+ 六大业务模块",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 结果图与上传原图通过静态目录提供给前端
app.mount("/files/outputs", StaticFiles(directory=str(settings.OUTPUT_DIR)), name="outputs")
app.mount("/files/uploads", StaticFiles(directory=str(settings.UPLOAD_DIR)), name="uploads")

app.include_router(api_router)


@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok", "app": "ai-photo-studio", "version": "0.1.0"}
