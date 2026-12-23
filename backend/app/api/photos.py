"""学生1：拍摄上传、真实图片校验、质检和规格裁剪。"""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.deps import get_current_user, get_db
from ..models import Photo, User
from ..schemas import (
    BatchExportIn,
    CropIn,
    PhotoOut,
    PurposeValidateIn,
    PurposeValidateOut,
    QualityOut,
)
from ..services.id_purpose import (
    batch_export_idphotos,
    list_purpose_rules,
    validate_photo_for_purpose,
)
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


def inspect_photo(db: Session, photo: Photo, *, mode: str = "strict") -> dict:
    path = local_photo_path(photo.path)
    quality = check_image(path) if mode == "strict" else check_image(path, mode=mode)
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
    crop_mode = "strict" if body.spec in {"one_inch", "two_inch", "small_two_inch"} else body.mode
    quality = inspect_photo(db, photo, mode=crop_mode)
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
        cropped_path = local_photo_path(path)
        result.quality = (
            check_image(cropped_path) if crop_mode == "strict" else check_image(cropped_path, mode=crop_mode)
        )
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


@router.get("/purpose-rules")
def purpose_rules():
    """F43 返回全部证件/头像用途规则及来源说明。"""
    return list_purpose_rules()


@router.post("/validate-purpose", response_model=PurposeValidateOut)
def validate_purpose(
    body: PurposeValidateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """F43 根据指定用途规则逐项校验照片（尺寸、人脸占比、底色、清晰度与文件体积）。"""
    photo = own_photo(db, user, body.photo_id)
    try:
        return validate_photo_for_purpose(local_photo_path(photo.path), body.purpose)
    except ValueError as error:
        raise HTTPException(400, str(error)) from None


@router.post("/batch-export")
def batch_export(
    body: BatchExportIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """F45 单张原图多规格与多纸张排版批量导出 ZIP。"""
    photo = own_photo(db, user, body.photo_id)
    try:
        zip_bytes, manifest = batch_export_idphotos(
            local_photo_path(photo.path),
            specs=body.specs,
            backgrounds=body.backgrounds,
            sheets=body.sheets,
            hair_refine=body.hair_refine,
        )
    except ValueError as error:
        raise HTTPException(400, str(error)) from None
    return Response(
        zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="AI-photo-batch-{photo.id}.zip"',
            "X-Export-Count": str(manifest["count"]),
            "Cache-Control": "private, no-store",
        },
    )
