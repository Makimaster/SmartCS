"""FastAPI 应用入口。

负责：注册路由、挂载中间件、统一异常处理、生命周期管理。
本地启动： uvicorn app.main:app --reload --port 8000
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import register_routers
from app.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import setup_logging

logger = setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动：初始化 Milvus Collection 等
    logger.info("SmartCS 后端启动中...")
    try:
        from app.services.knowledge.vector_store import init_collection
        await init_collection()
        logger.info("Milvus Collection 初始化完成")
    except Exception as e:
        logger.warning("Milvus Collection 初始化失败（服务可能未就绪）: %s", e)
    yield
    # 关闭：释放资源
    logger.info("SmartCS 后端已关闭。")


app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    debug=settings.DEBUG,
    lifespan=lifespan,
)

# CORS（开发期放开，生产请收紧 allow_origins）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)
register_routers(app)


@app.get(
    "/health",
    tags=["meta"],
    name="健康检查",
    summary="健康检查",
    description="返回服务状态、服务名和版本号，供 Docker Compose、负载均衡或监控探活使用。",
)
async def health() -> dict:
    """健康检查，供 docker-compose / 负载均衡探活。"""
    return {"status": "ok", "service": settings.APP_NAME, "version": "0.1.0"}
