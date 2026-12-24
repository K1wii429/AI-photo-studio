"""通用依赖：数据库会话、当前用户、角色校验（F31 RBAC）。"""
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from ..models import User
from .database import SessionLocal
from .security import decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")
oauth2_scheme_optional = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def get_db() -> Session:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_optional_user(
    token: str | None = Depends(oauth2_scheme_optional), db: Session = Depends(get_db)
) -> User | None:
    """可选登录态解析（供客服反馈等允许游客体验的接口使用）。"""
    if not token:
        return None
    try:
        payload = decode_token(token)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        return None
    user = db.get(User, user_id)
    if user is None or not user.active:
        return None
    return user


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    """解析 JWT 并取回用户；token 非法或缺字段统一 401。"""
    try:
        payload = decode_token(token)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        raise HTTPException(status_code=401, detail="登录状态无效或已过期") from None
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="用户不存在")
    # F31：被管理员停用的账号，已签发的 token 也必须失效
    if not user.active:
        raise HTTPException(status_code=403, detail="账号已被停用，请联系管理员")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    """F31 权限管理：非管理员直接 403。"""
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")
    return user


def require_staff(user: User = Depends(get_current_user)) -> User:
    """F31：工作人员或管理员（订单制作交付、售后处理、内容审核）。"""
    if user.role not in ("staff", "admin"):
        raise HTTPException(status_code=403, detail="需要工作人员或管理员权限")
    return user


def require_role(*roles: str):
    """F31 通用角色校验依赖工厂：require_role("staff", "admin")。"""
    allowed = frozenset(roles)

    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(status_code=403, detail="当前角色无权执行该操作")
        return user

    return dependency
