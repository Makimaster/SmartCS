"""数据看板接口：从 PostgreSQL + Redis 聚合真实数据。"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.response import ok
from app.db.session import get_db
from app.services.dashboard import dashboard_service

router = APIRouter()


@router.get(
    "/overview",
    name="看板核心指标",
    summary="看板核心指标",
    description="返回今日对话量、自动解决率、平均响应时间和满意度等核心指标。",
)
async def overview(db: AsyncSession = Depends(get_db)):
    """核心指标：今日对话量、自动解决率、平均响应时间、满意度。"""
    data = await dashboard_service.get_overview(db)
    return ok(data)


@router.get(
    "/trends",
    name="对话量趋势",
    summary="对话量趋势",
    description="按小时或按天返回对话量趋势图所需的标签和值。",
)
async def trends(period: str = "day", db: AsyncSession = Depends(get_db)):
    """对话量趋势（折/线图数据）。"""
    data = await dashboard_service.get_trends(db, period=period)
    return ok(data)


@router.get(
    "/intents",
    name="意图分布",
    summary="意图分布",
    description="返回 FAQ、订单、售后、推荐等用户意图分布数据。",
)
async def intent_distribution():
    """意图分布（饼图数据），从 Redis 读取模块2统计。"""
    data = await dashboard_service.get_intent_distribution()
    return ok({"distribution": data})


@router.get(
    "/hot-questions",
    name="热点问题",
    summary="热点问题",
    description="返回高频用户问题 Top-N，用于管理后台热点问题图表。",
)
async def hot_questions(limit: int = 10, db: AsyncSession = Depends(get_db)):
    """热点问题 Top-N（柱状图数据）。"""
    data = await dashboard_service.get_hot_questions(db, limit=limit)
    return ok({"questions": data})


@router.get(
    "/sentiment-trend",
    name="情感趋势",
    summary="情感趋势",
    description="返回最近 24 小时情感或满意度趋势数据。",
)
async def sentiment_trend():
    """情感趋势（24h）。"""
    data = await dashboard_service.get_sentiment_trend()
    return ok(data)
