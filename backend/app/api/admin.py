"""F22 模板选择（公开接口）+ F31/F32 后台管理（成员D，需管理员权限）。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..core.deps import get_db, require_admin
from ..models import Template, User
from ..schemas import TemplateIn, TemplateOut

templates_router = APIRouter(prefix="/api/templates", tags=["templates"])
admin_router = APIRouter(prefix="/api/admin", tags=["admin"])


@templates_router.get("", response_model=list[TemplateOut])
def list_templates(category: str | None = None, type: str | None = None, db: Session = Depends(get_db)):
    """F22 模板列表（登录用户可见的公开数据；未登录也可浏览）。"""
    query = db.query(Template).filter(Template.active.is_(True))
    selected = category or type
    if selected:
        query = query.filter(Template.category == selected)
    return query.order_by(Template.id.desc()).all()


@admin_router.get("/templates", response_model=list[TemplateOut])
def admin_list_templates(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    """F32 管理端：含未上架模板。"""
    return db.query(Template).order_by(Template.id.desc()).all()


@admin_router.post("/templates", response_model=TemplateOut)
def create_template(
    body: TemplateIn, db: Session = Depends(get_db), _: User = Depends(require_admin)
):
    """F32 新增模板/背景素材。TODO(成员D)：补模板图片上传。"""
    template = Template(**body.model_dump())
    db.add(template)
    db.commit()
    db.refresh(template)
    return template


@admin_router.patch("/templates/{template_id}/toggle", response_model=TemplateOut)
def toggle_template(
    template_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)
):
    """F32 上架/下架切换。"""
    template = db.get(Template, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="模板不存在")
    template.active = not template.active
    db.commit()
    db.refresh(template)
    return template


@admin_router.get("/users")
def list_users(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    """F31 用户管理（骨架：仅列表；TODO(成员D)：角色修改/禁用 + 审计日志）。"""
    users = db.query(User).order_by(User.id).all()
    return [{"id": u.id, "username": u.username, "role": u.role} for u in users]
