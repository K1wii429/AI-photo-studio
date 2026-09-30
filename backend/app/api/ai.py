"""F06/F07 质检 + F09 抠图 + F39 任务入口（对接成员A 编排器 / B / C 的实现）。"""
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.deps import get_current_user, get_db
from ..models import Photo, Task, User
from ..providers import get_provider
from ..schemas import MattingOut, QualityOut, TaskCreateIn, TaskOut
from ..services import imaging
from ..services.orchestrator import run_task, settings_path

router = APIRouter(prefix="/api/ai", tags=["ai"])


def _get_own_photo(db: Session, user: User, photo_id: int) -> Photo:
    photo = db.get(Photo, photo_id)
    if photo is None or photo.user_id != user.id:
        raise HTTPException(status_code=404, detail="照片不存在")
    return photo


@router.post("/check", response_model=QualityOut)
def check_quality(
    body: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """F06/F07 人脸与质量检测（云端 VL 由成员C 实现）。"""
    photo = _get_own_photo(db, user, int(body["photo_id"]))
    return get_provider().check_quality(settings_path(photo.path))


@router.post("/matting", response_model=MattingOut)
def matting(
    body: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """F09 智能抠图（rembg，成员B；未安装时自动 mock）。"""
    photo = _get_own_photo(db, user, int(body["photo_id"]))
    web_path, is_mock = imaging.run_matting(settings_path(photo.path))
    return MattingOut(image_path=web_path, mock=is_mock)


@router.post("/tasks", response_model=TaskOut)
def create_task(
    body: TaskCreateIn,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """F39 提交生成任务：选择路线（cloud/local）并异步执行。"""
    photo = _get_own_photo(db, user, body.photo_id)
    task = Task(
        user_id=user.id,
        photo_id=photo.id,
        route=body.route or None,  # None → 编排器用配置默认
        template_id=body.template_id,
        params=body.params,
    )
    # route 在提交时立即解析，便于前端确认最终路线
    task.route = body.route or settings.AI_DEFAULT_ROUTE
    db.add(task)
    db.commit()
    db.refresh(task)
    background.add_task(run_task, task.id)
    return task


@router.get("/tasks/{task_id}", response_model=TaskOut)
def get_task(
    task_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """F39 前端轮询：进度 / 状态 / 结果 / 错误统一从这里拿。"""
    task = db.get(Task, task_id)
    if task is None or task.user_id != user.id:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task
