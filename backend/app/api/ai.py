"""AI 处理入口：质检与任务编排（成员A）+ 本地图像处理接口（成员B）。

成员B 负责的接口：
    POST /api/ai/matting             F09 智能抠图（透明底 PNG）
    POST /api/ai/beautify            F11 美颜 + F13 肤色光照
    POST /api/ai/replace-background   F10 背景替换（本地合成路线）
"""

from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.deps import get_current_user, get_db
from ..models import Photo, Task, Template, User
from ..providers import get_provider
from ..schemas import (
    BeautifyIn,
    BeautifyOut,
    MattingOut,
    PhotoCheckIn,
    QualityOut,
    ReplaceBackgroundIn,
    ReplaceBackgroundOut,
    TaskCreateIn,
    TaskOut,
)
from ..services import imaging
from ..services.orchestrator import run_task, settings_path
from .photos import inspect_photo, own_photo

router = APIRouter(prefix="/api/ai", tags=["ai"])
tasks_router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.post("/check", response_model=QualityOut)
def check_quality(
    body: PhotoCheckIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return inspect_photo(db, own_photo(db, user, body.photo_id))


@router.post("/matting", response_model=MattingOut)
def matting(
    body: PhotoCheckIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    photo = own_photo(db, user, body.photo_id)
    web_path, is_mock = imaging.run_matting(settings_path(photo.path))
    derived = register_processed(db, user, photo, web_path, 'matting', is_mock)
    return MattingOut(image_path=web_path, mock=is_mock, processed_id=derived.id)


def register_processed(db, user, photo, web_path, status, is_mock=False):
    """Track every local output in the existing private resource ownership table."""
    derived = Photo(user_id=user.id, filename=photo.filename, path=web_path,
                    consent=photo.consent, status=status + ('_mock' if is_mock else ''),
                    width=photo.width, height=photo.height)
    db.add(derived)
    db.commit()
    db.refresh(derived)
    return derived


@router.post('/beautify', response_model=BeautifyOut)
def beautify(body: BeautifyIn, user: User = Depends(get_current_user),
             db: Session = Depends(get_db)):
    photo = own_photo(db, user, body.photo_id)
    web_path = imaging.beautify(settings_path(photo.path), smooth=body.smooth,
                               brightness=body.brightness, contrast=body.contrast,
                               whiten=body.whiten)
    derived = register_processed(db, user, photo, web_path, 'beautify')
    return BeautifyOut(image_path=web_path, processed_id=derived.id)


@router.post('/replace-background', response_model=ReplaceBackgroundOut)
def replace_background(body: ReplaceBackgroundIn, user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    photo = own_photo(db, user, body.photo_id)
    background_image = None
    if body.template_id:
        template = db.get(Template, body.template_id)
        if not template or not template.active or template.category != 'background':
            raise HTTPException(400, '请选择已上架的背景模板')
        prefix = '/files/templates/'
        name = (template.image_path or '').removeprefix(prefix)
        path = settings.TEMPLATE_DIR / name
        if (not (template.image_path or '').startswith(prefix) or not name
                or '/' in name or '\\' in name or Path(name).name != name
                or path.resolve().parent != settings.TEMPLATE_DIR.resolve() or not path.is_file()):
            raise HTTPException(400, '背景素材不存在或路径无效')
        background_image = str(path)
    web_path, is_mock = imaging.replace_background(
        settings_path(photo.path), color=body.color, background_image=background_image,
        tone_match=body.tone_match, shadow=body.shadow,
    )
    derived = register_processed(db, user, photo, web_path, 'background', is_mock)
    return ReplaceBackgroundOut(image_path=web_path, mock=is_mock, processed_id=derived.id)


@router.post("/beautify", response_model=BeautifyOut)
def beautify(
    body: BeautifyIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """F11 美颜 + F13 肤色光照：本地 OpenCV 处理，无需调用云端，秒级返回。"""
    photo = own_photo(db, user, body.photo_id)
    return BeautifyOut(
        image_path=imaging.beautify(
            settings_path(photo.path),
            smooth=body.smooth,
            brightness=body.brightness,
            contrast=body.contrast,
            whiten=body.whiten,
        )
    )


@router.post("/replace-background", response_model=ReplaceBackgroundOut)
def replace_background(
    body: ReplaceBackgroundIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """F10 背景替换（本地合成路线）：抠图 + 纯色/渐变/自定义背景 + 色调协调 + 投影。"""
    photo = own_photo(db, user, body.photo_id)

    background_image = None
    if body.template_id:
        template = db.get(Template, body.template_id)
        if template is None or not template.active:
            raise HTTPException(400, "背景模板不存在或已下架")
        if not template.image_path:
            raise HTTPException(400, "该模板还没有背景图素材")
        background_image = settings_path(template.image_path)

    web_path, is_mock = imaging.replace_background(
        settings_path(photo.path),
        color=body.color,
        background_image=background_image,
        tone_match=body.tone_match,
        shadow=body.shadow,
    )
    return ReplaceBackgroundOut(image_path=web_path, mock=is_mock)


@tasks_router.get("/routes")
def routes(user: User = Depends(get_current_user)):
    return {
        "default": settings.AI_DEFAULT_ROUTE,
        "routes": [
            {"value": route, "mock": bool(get_provider(route).mock_mode)}
            for route in ("cloud", "local")
        ],
    }


@tasks_router.post("", response_model=TaskOut)
@router.post("/tasks", response_model=TaskOut)
def create_task(
    body: TaskCreateIn,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    photo = own_photo(db, user, body.photo_id)
    template = None
    if body.template_id:
        template = db.get(Template, body.template_id)
        if template is None or not template.active:
            raise HTTPException(400, "模板不存在或已下架，请重新选择")
    params = body.params.model_dump(exclude_none=True)
    if not params.get('category') and template:
        params['category'] = template.category
    id_photo = params.get('category') == 'idphoto'
    selected = 'local' if id_photo else (body.route or settings.AI_DEFAULT_ROUTE)
    provider = get_provider(selected)
    if selected == "cloud" and not photo.consent:
        raise HTTPException(403, "原图上云前必须取得授权，请重新上传并勾选授权")
    quality = inspect_photo(db, photo)
    if not quality["passed"]:
        raise HTTPException(400, "照片未通过质检：" + "；".join(quality["issues"]))
    task = Task(
        user_id=user.id,
        photo_id=photo.id,
        route=selected,
        template_id=body.template_id,
        params=params,
        mock=False if id_photo else bool(provider.mock_mode),
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    background.add_task(run_task, task.id)
    return task


@tasks_router.get("", response_model=list[TaskOut])
def list_tasks(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(Task).filter(Task.user_id == user.id).order_by(Task.id.desc()).limit(50).all()


def own_task(db: Session, user: User, task_id: int) -> Task:
    task = db.get(Task, task_id)
    if task is None or task.user_id != user.id:
        raise HTTPException(404, "任务不存在")
    return task


@tasks_router.get("/{task_id}", response_model=TaskOut)
@router.get("/tasks/{task_id}", response_model=TaskOut)
def get_task(task_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return own_task(db, user, task_id)


@tasks_router.post("/{task_id}/retry", response_model=TaskOut)
def retry_task(
    task_id: int,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    old = own_task(db, user, task_id)
    if old.status != "failed":
        raise HTTPException(400, "仅失败的任务可以重试")
    params = {k: v for k, v in old.params.items() if k != '_cloud_job'}
    new = create_task(
        TaskCreateIn(
            photo_id=old.photo_id, route=old.route, template_id=old.template_id, params=params
        ),
        background,
        user,
        db,
    )
    job = old.params.get('_cloud_job')
    if job and job.get('state') not in ('FAILED', 'CANCELED'):
        new.params = {**new.params, '_cloud_job': job}
        db.commit()
        db.refresh(new)
    return new
