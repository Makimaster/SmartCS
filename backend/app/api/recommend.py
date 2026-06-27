"""推荐接口（模块 4）。"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.response import ok
from app.db.session import get_db
from app.schemas.recommend import PersonalizedRequest, RecommendEventRequest
from app.services.recommend import (
    collaborative,
    event_service,
    hot_recommender,
    product_embedding,
    strategies,
    user_profile,
)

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
    description="根据指定商品返回真实订单共现较强的类似款或搭配款商品。",
)
async def related(product_id: int, limit: int = 5, db: AsyncSession = Depends(get_db)):
    """关联推荐。"""
    products = await collaborative.related(db=db, product_id=product_id, limit=limit)
    return ok({"products": [product.model_dump() for product in products]})


@router.post(
    "/products/rebuild-embeddings",
    name="重建商品向量",
    summary="重建商品向量",
    description="从 PostgreSQL 商品表读取商品，生成向量并写入 Milvus product_embeddings 集合。",
)
async def rebuild_product_embeddings(db: AsyncSession = Depends(get_db)):
    """重建商品向量。"""
    rebuilt_count = await product_embedding.rebuild_all(db=db)
    return ok({"rebuilt_count": rebuilt_count})


@router.post(
    "/products/{product_id}/sync-embedding",
    name="同步单个商品向量",
    summary="同步单个商品向量",
    description="从 PostgreSQL 商品表读取单个商品，增量同步到 Milvus product_embeddings 集合。",
)
async def sync_product_embedding(product_id: int, db: AsyncSession = Depends(get_db)):
    """增量同步单个商品向量。"""
    synced = await product_embedding.sync_product(product_id, db=db)
    return ok({"product_id": product_id, "synced": synced})


@router.delete(
    "/products/{product_id}/embedding",
    name="删除单个商品向量",
    summary="删除单个商品向量",
    description="删除 Milvus product_embeddings 集合中的单个商品向量，用于商品删除或下架后的索引同步。",
)
async def delete_product_embedding(product_id: int):
    """删除单个商品向量。"""
    deleted = await product_embedding.delete_product(product_id)
    return ok({"product_id": product_id, "deleted": deleted})


@router.post(
    "/events",
    name="推荐反馈事件",
    summary="推荐反馈事件",
    description="接收推荐曝光、点击、加购和购买事件，供后续反馈闭环、效果分析和排序优化使用。",
)
async def record_recommend_event(req: RecommendEventRequest, db: AsyncSession = Depends(get_db)):
    """接收推荐反馈事件。"""
    event = await event_service.record_event(db, req)
    return ok(event.model_dump())


@router.get(
    "/events/stats",
    name="推荐反馈统计",
    summary="推荐反馈统计",
    description="按最近 N 小时聚合推荐曝光、点击、加购和购买事件，供运营分析和反馈闭环使用。",
)
async def recommend_event_stats(hours: int = 24, db: AsyncSession = Depends(get_db)):
    """查询推荐反馈事件统计。"""
    stats = await event_service.get_event_stats(db=db, hours=hours)
    return ok(stats)


@router.get(
    "/users/{user_id}/profile",
    name="推荐用户画像",
    summary="推荐用户画像",
    description="基于推荐反馈事件提取用户偏好类目、近期商品和价格区间，供个性化推荐联调使用。",
)
async def recommend_user_profile(
    user_id: str,
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """查询推荐用户画像。"""
    profile = await user_profile.get_user_profile(db=db, user_id=user_id, limit=limit)
    return ok(profile)
