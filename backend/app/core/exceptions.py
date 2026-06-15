"""统一异常与全局异常处理。

业务代码请抛出 BizError 的子类，由这里统一转成 JSON 响应，
保证前端拿到稳定的 {code, message, data} 结构。
"""
import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

logger = logging.getLogger("smartcs")


class BizError(Exception):
    """业务异常基类。"""

    code: int = 40000
    status_code: int = 400

    def __init__(self, message: str = "业务处理失败", data=None):
        self.message = message
        self.data = data
        super().__init__(message)


class NotFoundError(BizError):
    code = 40400
    status_code = 404


class LLMError(BizError):
    code = 50010
    status_code = 502


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(BizError)
    async def _biz_handler(request: Request, exc: BizError):
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message, "data": exc.data},
        )

    @app.exception_handler(Exception)
    async def _unknown_handler(request: Request, exc: Exception):
        logger.exception("未捕获异常: %s", exc)
        return JSONResponse(
            status_code=500,
            content={"code": 50000, "message": "服务器内部错误", "data": None},
        )
