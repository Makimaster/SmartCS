"""数据看板接口（模块 6 前端对接，统计逻辑可由模块 2/5 协同提供）。"""
from fastapi import APIRouter

from app.core.response import ok

router = APIRouter()


@router.get("/overview")
async def overview():
    """核心指标：今日对话量、自动解决率、平均响应时间、满意度。TODO。"""
    return ok(
        {
            "total_conversations": 0,
            "auto_resolve_rate": 0.0,
            "avg_response_ms": 0,
            "satisfaction": 0.0,
        }
    )


@router.get("/trends")
async def trends(period: str = "day"):
    """对话量趋势（折线图数据）。TODO。"""
    return ok({"period": period, "series": []})


@router.get("/intents")
async def intent_distribution():
    """意图分布（饼图数据）。TODO。"""
    return ok({"distribution": {}})


@router.get("/hot-questions")
async def hot_questions(limit: int = 10):
    """热点问题 Top-N（柱状图数据）。TODO。"""
    return ok({"questions": []})
