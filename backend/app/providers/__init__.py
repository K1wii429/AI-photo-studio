"""Provider 工厂：F39 路由选择在这里落地（cloud | local）。"""
from fastapi import HTTPException

from .base import ImageEditProvider
from .dashscope import DashScopeProvider
from .local_diffusion import LocalDiffusionProvider

_REGISTRY: dict[str, type[ImageEditProvider]] = {
    "cloud": DashScopeProvider,
    "local": LocalDiffusionProvider,
}


def get_provider(route: str | None = None) -> ImageEditProvider:
    from ..core.config import settings

    route = (route or settings.AI_DEFAULT_ROUTE).lower()
    cls = _REGISTRY.get(route)
    if cls is None:
        raise HTTPException(status_code=400, detail=f"未知路线：{route}（可选 cloud/local）")
    return cls()
