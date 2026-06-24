"""系统配置接口（模块 6 配置页）。"""
from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.response import ok

router = APIRouter()


class SystemSettings(BaseModel):
    temperature: float = Field(default=0.7, ge=0, le=2)
    top_p: float = Field(default=0.9, ge=0, le=1)
    max_tokens: int = Field(default=2048, ge=256, le=8192)
    escalate_threshold: int = Field(default=2, ge=1, le=5)
    recommend_count: int = Field(default=10, ge=5, le=20)


_settings = SystemSettings()


@router.get("")
async def get_settings():
    """读取当前系统配置。"""
    return ok(data=_settings.model_dump())


@router.put("")
async def update_settings(req: SystemSettings):
    """更新系统配置。当前为进程内配置，重启后恢复默认。"""
    global _settings
    _settings = req
    return ok(data=_settings.model_dump())
