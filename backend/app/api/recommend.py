"""推荐接口（模块 4）。"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.response import ok
from app.db.session import get_db
from app.schemas.recommend import PersonalizedRequest
from app.services.recommend import collaborative, hot_recommender, strategies

router = APIRouter()


@router.post(
    "/personalized",
    name="个性化推荐",
    summary="个性化推荐",
    description="根据会话上下文选择推荐策略并返回商品列表、推荐理由和需求标签。",
)
async def personalized(req: PersonalizedRequest, db: AsyncSession = Depends(get_db)):
    """个性化推荐。"""
    result = await strategies.recommend(req=req, db=db)
    return ok(result.model_dump())


@router.get(
    "/hot",
    name="热门推荐",
    summary="热门推荐",
    description="按热度返回商品列表，支持按类目过滤，适合冷启动和兜底场景。",
)
async def hot(category: str = "", limit: int = 10, db: AsyncSession = Depends(get_db)):
    """热门推荐。"""
    products = await hot_recommender.top_n(db=db, category=category, limit=limit)
    return ok({"products": [product.model_dump() for product in products]})


@router.get(
    "/related/{product_id}",
    name="关联推荐",
    summary="关联推荐",
    description="根据指定商品返回类似款、搭配款或 Mock 共购关系较强的商品。",
)
async def related(product_id: int, limit: int = 5, db: AsyncSession = Depends(get_db)):
    """关联推荐。"""
    products = await collaborative.related(db=db, product_id=product_id, limit=limit)
    return ok({"products": [product.model_dump() for product in products]})
