"""推荐策略调度。"""
import re

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.recommend import PersonalizedRequest, RecommendationResult
from app.services.recommend import collaborative, hot_recommender, llm_recommender


def _history_text(req: PersonalizedRequest) -> str:
    parts = [message.content for message in req.conversation_history]
    if req.current_query:
        parts.append(req.current_query)
    return "\n".join(parts)


def _extract_product_id(text: str) -> int | None:
    match = re.search(r"(?:商品|product_id|id)?\s*#?(\d{3,})", text, re.IGNORECASE)
    if not match:
        return None
    return int(match.group(1))


def _asks_for_related(text: str) -> bool:
    return any(word in text for word in ["类似", "相关", "搭配", "同款", "买了这个", "这个"])


def _asks_for_hot(text: str) -> bool:
    return any(word in text for word in ["热门", "销量", "爆款", "排行榜"])


def _has_semantic_need(text: str) -> bool:
    return any(
        word in text
        for word in ["推荐", "送", "礼物", "预算", "适合", "宿舍", "通勤", "旅行", "高颜值", "精致", "实用"]
    )


async def recommend(
    req: PersonalizedRequest,
    db: AsyncSession | None = None,
) -> RecommendationResult:
    """根据上下文选择推荐策略并返回统一推荐结果。"""
    text = _history_text(req)

    if _asks_for_related(text):
        product_id = _extract_product_id(text)
        if product_id is not None:
            products = await collaborative.related(db=db, product_id=product_id, limit=req.limit)
            if products:
                return RecommendationResult(
                    strategy="collaborative",
                    reason="根据你提到的商品，为你推荐相似或可搭配的商品。",
                    products=products,
                    debug_info={
                        "fallback": False,
                        "retrieval_count": len(products),
                        "filtered_count": len(products),
                        "route_reason": "识别到类似款或搭配款需求",
                    },
                )

    if _asks_for_hot(text) or not _has_semantic_need(text):
        products = await hot_recommender.top_n(db=db, category=req.category or "", limit=req.limit)
        return RecommendationResult(
            strategy="popular",
            reason="当前需求较宽泛，先为你推荐近期热门商品。",
            products=products,
            debug_info={
                "fallback": False,
                "retrieval_count": len(products),
                "filtered_count": len(products),
                "route_reason": "热门或冷启动推荐",
            },
        )

    semantic_result = await llm_recommender.recommend(req.conversation_history, limit=req.limit, db=db)
    if semantic_result.products:
        return semantic_result

    fallback_category = semantic_result.need_tags.category_intent or req.category or ""
    products = await hot_recommender.top_n(db=db, category=fallback_category, limit=req.limit)
    return RecommendationResult(
        strategy="popular",
        reason="语义推荐暂未召回结果，已为你切换到热门推荐。",
        need_tags=semantic_result.need_tags,
        products=products,
        debug_info={
            "fallback": True,
            "retrieval_count": len(products),
            "filtered_count": len(products),
            "route_reason": "语义推荐为空，回退热门推荐",
        },
    )
