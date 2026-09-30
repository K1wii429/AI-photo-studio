"""F04 照片上传（F03 摄像头拍摄在前端实现）+ F05 格式校验。

隐私规则：REQUIRE_UPLOAD_CONSENT=True 时必须勾选授权才允许上传（需求文档"隐私保护"）。
"""
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.deps import get_current_user, get_db
from ..models import Photo, User
from ..schemas import PhotoOut

router = APIRouter(prefix="/api/photos", tags=["photos"])

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_SIZE = 10 * 1024 * 1024  # 10MB


@router.post("/upload", response_model=PhotoOut)
async def upload(
    file: UploadFile = File(...),
    consent: bool = Form(False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail=f"仅支持 {', '.join(ALLOWED_TYPES)} 格式")
    if settings.REQUIRE_UPLOAD_CONSENT and not consent:
        raise HTTPException(status_code=403, detail="请先勾选照片使用授权（隐私合规要求）")

    data = await file.read()
    if len(data) > MAX_SIZE:
        raise HTTPException(status_code=413, detail="图片不能超过 10MB")

    ext = Path(file.filename or "photo.jpg").suffix.lower() or ".jpg"
    saved_name = f"{uuid.uuid4().hex}{ext}"
    (settings.UPLOAD_DIR / saved_name).write_bytes(data)

    photo = Photo(
        user_id=user.id,
        filename=file.filename or saved_name,
        path=f"/files/uploads/{saved_name}",
        consent=consent,
    )
    db.add(photo)
    db.commit()
    db.refresh(photo)
    return photo


@router.get("", response_model=list[PhotoOut])
def my_photos(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(Photo).filter(Photo.user_id == user.id).order_by(Photo.id.desc()).all()
