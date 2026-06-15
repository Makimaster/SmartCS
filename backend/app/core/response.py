"""统一响应封装。所有正常返回请用 ok() 包裹，保证前后端契约一致。"""
from typing import Any


def ok(data: Any = None, message: str = "success") -> dict:
    return {"code": 0, "message": message, "data": data}
