"""图片资源同样鉴权，避免公开静态地址绕过作品权限。"""

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.deps import get_current_user, get_db
from ..models import Photo, Task, Template, User, Work
from ..services.orchestrator import settings_path

router = APIRouter(prefix='/files', tags=['assets'])
IMAGE_MEDIA_TYPES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
                     '.webp': 'image/webp'}


@router.get('/templates/{name}')
def template_image(name: str, db: Session = Depends(get_db)):
    """上架模板图与公开模板列表保持一致；用户原图仍需鉴权。"""
    if not name or name in ('.', '..') or '/' in name or '\\' in name:
        raise HTTPException(404, '图片不存在')
    path = f'/files/templates/{name}'
    listed = db.query(Template).filter(Template.active.is_(True),
                                       Template.image_path == path).first()
    file = settings.TEMPLATE_DIR / name
    if not listed or not file.is_file() or file.resolve().parent != settings.TEMPLATE_DIR.resolve():
        raise HTTPException(404, '图片不存在')
    return FileResponse(file, media_type=IMAGE_MEDIA_TYPES.get(Path(file).suffix.lower()),
                        headers={'Cache-Control': 'no-store'})


@router.get('/{kind}/{name}')
def image(kind: str, name: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    path = f'/files/{kind}/{name}'
    allowed = db.query(Photo).filter(Photo.user_id == user.id, Photo.path == path).first()
    if kind == 'outputs':
        allowed = allowed or db.query(Work).filter(
            Work.user_id == user.id, (Work.image_path == path) | (Work.source_path == path)
        ).first()
        allowed = allowed or any(path in (task.results or []) for task in
                                 db.query(Task).filter(Task.user_id == user.id).all())
    if kind not in ('uploads', 'outputs') or not allowed:
        raise HTTPException(404, '图片不存在')
    try:
        file = settings_path(path)
    except ValueError:
        raise HTTPException(404, '图片不存在') from None
    return FileResponse(file, media_type=IMAGE_MEDIA_TYPES.get(Path(file).suffix.lower()),
                        headers={'Cache-Control': 'private, no-store'})
