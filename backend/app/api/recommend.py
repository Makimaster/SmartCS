"""推荐接口（模块 4 负责）。"""
from fastapi import APIRouter
from pydantic import BaseModel

from app.core.response import ok

router = APIRouter()


class PersonalizedRequest(BaseModel):
    conversation_history: list[dict]
    user_id: str | None = None


@router.post("/personalized")
async def personalized(req: PersonalizedRequest):
    """个性化推荐。TODO(模块4): strategies 调度三层策略。"""
    return ok({"products": [], "reason": "", "strategy": "popular"})


@router.get("/hot")
async def hot(category: str = "", limit: int = 10):
    """热门推荐。TODO(模块4): hot_recommender。"""
    return ok({"products": []})


@router.get("/related/{product_id}")
async def related(product_id: int, limit: int = 5):
    """关联推荐。TODO(模块4): collaborative。"""
    return ok({"products": []})
