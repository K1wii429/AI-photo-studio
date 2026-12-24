"""API 路由包：六个模块路由在此聚合（见项目实施方案 1.5 接口契约）。"""
from fastapi import APIRouter

from . import admin, ai, auth, feedback, orders, photos, works

api_router = APIRouter()
api_router.include_router(auth.auth_router)
api_router.include_router(auth.users_router)
api_router.include_router(photos.router)
api_router.include_router(ai.router)
api_router.include_router(ai.tasks_router)
api_router.include_router(works.router)
api_router.include_router(orders.router)
api_router.include_router(orders.payments_router)
api_router.include_router(feedback.router)
api_router.include_router(admin.templates_router)
api_router.include_router(admin.admin_router)
