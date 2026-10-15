"""学生1：拍摄上传、真实图片校验、质检和规格裁剪。"""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.deps import get_current_user, get_db
from ..models import Photo, User
from ..schemas import CropIn, PhotoOut, QualityOut
from ..services.photo_tools import (
    MAX_SIZE,
    check_image,
    crop_image,
    decode_image,
    inspect_image,
    local_photo_path,
    save_image,
)

router = APIRouter(prefix="/api/photos", tags=["photos"])


@router.post("/guidance", response_model=QualityOut)
async def camera_guidance(file: UploadFile = File(...), user: User = Depends(get_current_user)):
    """Local, authenticated frame inspection without persisting or sending frames to a provider."""
    data = await file.read(MAX_SIZE + 1)
    await file.close()
    if len(data) > MAX_SIZE:
        raise HTTPException(413, "图片不能超过 10MB")
    return inspect_image(decode_image(data))


def own_photo(db: Session, user: User, photo_id: int) -> Photo:
    photo = db.get(Photo, photo_id)
    if photo is None or photo.user_id != user.id:
        raise HTTPException(404, "照片不存在")
    return photo


def inspect_photo(db: Session, photo: Photo) -> dict:
    quality = check_image(local_photo_path(photo.path))
    photo.quality = quality
    photo.status = "checked" if quality["passed"] else "rejected"
    db.commit()
    return quality


@router.post("/upload", response_model=PhotoOut)
async def upload(
    file: UploadFile = File(...),
    consent: bool = Form(False),
    local_only: bool = Form(False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if settings.REQUIRE_UPLOAD_CONSENT and not consent:
        raise HTTPException(403, "请先确认照片为本人或已获授权")
    data = await file.read(MAX_SIZE + 1)
    await file.close()
    if len(data) > MAX_SIZE:
        raise HTTPException(413, "图片不能超过 10MB")
    image = decode_image(data)
    path = save_image(image)
    photo = Photo(
        user_id=user.id,
        filename=(file.filename or "camera.jpg")[:255],
        path=path,
        # Ownership confirmation permits upload, but local-only does not authorize cloud use.
        consent=consent and not local_only,
        width=image.width,
        height=image.height,
    )
    db.add(photo)
    try:
        db.commit()
        db.refresh(photo)
    except Exception:
        db.rollback()
        from pathlib import Path

        (settings.UPLOAD_DIR / Path(path).name).unlink(missing_ok=True)
        raise
    return photo


@router.get("", response_model=list[PhotoOut])
def my_photos(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(Photo).filter(Photo.user_id == user.id).order_by(Photo.id.desc()).all()


@router.post("/crop", response_model=PhotoOut)
def crop(body: CropIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    photo = own_photo(db, user, body.photo_id)
    quality = inspect_photo(db, photo)
    if not quality["passed"]:
        raise HTTPException(400, "请先重拍或重传合格照片：" + "；".join(quality["issues"]))
    image, _ = crop_image(local_photo_path(photo.path), body.spec, quality["faces"][0])
    path = save_image(image, "crop")
    result = Photo(
        user_id=user.id,
        filename=f"{body.spec}_{photo.filename}"[:255],
        path=path,
        consent=photo.consent,
        width=image.width,
        height=image.height,
        status="cropped",
    )
    try:
        # Inspect the actual output before recording it; a rejected crop stays visible for recovery.
        result.quality = check_image(local_photo_path(path))
        result.status = "cropped" if result.quality["passed"] else "rejected"
        db.add(result)
        db.commit()
        db.refresh(result)
    except Exception:
        db.rollback()
        from pathlib import Path

        (settings.UPLOAD_DIR / Path(path).name).unlink(missing_ok=True)
        raise
    return result
