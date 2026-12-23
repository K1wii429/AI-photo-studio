"""F01–F02 注册登录 + 个人资料（成员A）。"""

import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.security import OAuth2PasswordRequestForm
from PIL import Image, ImageOps
from sqlalchemy import false, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core.deps import get_current_user, get_db
from ..core.security import create_token, hash_password, verify_password
from ..models import Photo, User
from ..schemas import (
    EMAIL_PATTERN,
    PHONE_PATTERN,
    ProfileIn,
    RegisterIn,
    TokenOut,
    UserOut,
    normalize_identity,
)
from ..services.photo_tools import MAX_SIZE, decode_image, save_image

auth_router = APIRouter(prefix="/api/auth", tags=["auth"])
users_router = APIRouter(prefix="/api/users", tags=["users"])


def identity_query(db: Session, identity: str):
    query = db.query(User)
    try:
        identity = normalize_identity(identity)
    except ValueError:
        return query.filter(false())
    if not identity:
        return query.filter(false())
    conditions = [User.username == identity]
    if re.fullmatch(EMAIL_PATTERN, identity):
        conditions.extend((func.lower(User.username) == identity,
                           func.lower(User.email) == identity))
    elif re.fullmatch(PHONE_PATTERN, identity):
        # Match historical usernames that were saved before contact normalization.
        username_phone = func.replace(func.replace(User.username, " ", ""), "-", "")
        conditions.extend((username_phone == identity, User.phone == identity))
    return query.filter(or_(*conditions))


@auth_router.post("/register", response_model=UserOut)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if identity_query(db, data.username).first():
        raise HTTPException(status_code=400, detail="用户名已被占用")
    # 约定：第一个注册的用户自动成为管理员（方便进入后台）
    is_first = db.query(User).count() == 0
    user = User(
        username=data.username,
        email=data.username if re.fullmatch(EMAIL_PATTERN, data.username) else "",
        phone=data.username if re.fullmatch(PHONE_PATTERN, data.username) else "",
        password_hash=hash_password(data.password),
        role="admin" if is_first else "user",
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="用户名已被占用") from None
    db.refresh(user)
    return user


@auth_router.post("/login", response_model=TokenOut)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    identity = form.username.strip()
    if not identity:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    candidates = identity_query(db, identity).all()
    user = candidates[0] if len(candidates) == 1 else None
    if not user or not verify_password(form.password, user.password_hash):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    # F31：被管理员停用的账号不能登录，已签发的 token 也会被 get_current_user 拒绝
    if not user.active:
        raise HTTPException(status_code=403, detail="账号已被停用，请联系管理员")
    return TokenOut(access_token=create_token(user.id, user.role))


@users_router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@users_router.put("/me", response_model=UserOut)
def update_me(
    body: ProfileIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    fields = body.model_dump(exclude_unset=True)
    for field in ("email", "phone"):
        value = fields.get(field)
        if value and identity_query(db, value).filter(User.id != user.id).first():
            raise HTTPException(409, "该联系方式已被其他账号使用")
    for name, value in fields.items():
        setattr(user, name, value)
    db.commit()
    db.refresh(user)
    return user


@users_router.post("/me/avatar", response_model=UserOut)
async def update_avatar(
    file: UploadFile = File(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    data = await file.read(MAX_SIZE + 1)
    await file.close()
    if len(data) > MAX_SIZE:
        raise HTTPException(413, "图片不能超过 10MB")
    image = ImageOps.fit(decode_image(data), (512, 512), Image.Resampling.LANCZOS)
    path = save_image(image, "avatar")
    avatar = Photo(user_id=user.id, filename="avatar.jpg", path=path, consent=False,
                   width=512, height=512, status="avatar")
    db.add(avatar)
    user.avatar_path = path
    try:
        db.commit()
        db.refresh(user)
    except Exception:
        db.rollback()
        from ..core.config import settings

        (settings.UPLOAD_DIR / Path(path).name).unlink(missing_ok=True)
        raise
    return user
