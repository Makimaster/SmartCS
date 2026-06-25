"""路由注册中心。所有模块的 router 在此统一挂载到 app。"""
from fastapi import FastAPI

from app.api import business, chat, dashboard, knowledge, recommend, settings as settings_api
from app.config import settings


def register_routers(app: FastAPI) -> None:
    prefix = settings.API_PREFIX
    app.include_router(chat.router, prefix=f"{prefix}/chat", tags=["chat 对话"])
    app.include_router(
        knowledge.router, prefix=f"{prefix}/knowledge", tags=["knowledge 知识库"]
    )
    app.include_router(
        business.router, prefix=f"{prefix}/business", tags=["business 业务"]
    )
    app.include_router(
        recommend.router, prefix=f"{prefix}/recommend", tags=["recommend 推荐"]
    )
    app.include_router(
        dashboard.router, prefix=f"{prefix}/dashboard", tags=["dashboard 看板"]
    )
    app.include_router(
        settings_api.router, prefix=f"{prefix}/settings", tags=["settings 配置"]
    )
