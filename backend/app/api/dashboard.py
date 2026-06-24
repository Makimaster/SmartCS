"""数据看板接口：从 PostgreSQL + Redis 聚合真实数据。"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.response import ok
from app.db.session import get_db
from app.services.dashboard import dashboard_service

router = APIRouter()


@router.get("/overview")
async def overview(db: AsyncSession = Depends(get_db)):
    """核心指标：今日对话量、自动解决率、平均响应时间、满意度。"""
    data = await dashboard_service.get_overview(db)
    return ok(data)


@router.get("/trends")
async def trends(period: str = "day", db: AsyncSession = Depends(get_db)):
    """对话量趋势（折/线图数据）。"""
    data = await dashboard_service.get_trends(db, period=period)
    return ok(data)


@router.get("/intents")
async def intent_distribution():
    """意图分布（饼图数据），从 Redis 读取模块2统计。"""
    data = await dashboard_service.get_intent_distribution()
    return ok({"distribution": data})


@router.get("/hot-questions")
async def hot_questions(limit: int = 10, db: AsyncSession = Depends(get_db)):
    """热点问题 Top-N（柱状图数据）。"""
    data = await dashboard_service.get_hot_questions(db, limit=limit)
    return ok({"questions": data})


@router.get("/sentiment-trend")
async def sentiment_trend():
    """情感趋势（24h）。"""
    data = await dashboard_service.get_sentiment_trend()
    return ok(data)
