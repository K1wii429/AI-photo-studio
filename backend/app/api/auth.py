"""F01–F02 注册登录 + 个人资料（成员A）。"""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core.deps import get_current_user, get_db
from ..core.security import create_token, hash_password, verify_password
from ..models import User
from ..schemas import ProfileIn, RegisterIn, TokenOut, UserOut

auth_router = APIRouter(prefix="/api/auth", tags=["auth"])
users_router = APIRouter(prefix="/api/users", tags=["users"])


@auth_router.post("/register", response_model=UserOut)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == data.username).first():
        raise HTTPException(status_code=400, detail="用户名已被占用")
    # 约定：第一个注册的用户自动成为管理员（方便进入后台）
    is_first = db.query(User).count() == 0
    user = User(
        username=data.username,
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
    user = db.query(User).filter(User.username == form.username).first()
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
    user.display_name = body.display_name.strip()
    user.email = body.email.strip()
    db.commit()
    db.refresh(user)
    return user
