"""推荐策略调度。"""
import re

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.recommend import PersonalizedRequest, RecommendationResult
from app.services.recommend import collaborative, hot_recommender, llm_recommender

POPULAR_CATEGORIES = ["3C数码", "服饰", "美妆", "食品", "家居"]
SEMANTIC_CATEGORY_WORDS = [
    "礼品",
    "礼物",
    "手机壳",
    "耳机",
    "键盘",
    "数码",
    "手机",
    "电脑",
    "充电",
    "零食",
    "饼干",
    "夜宵",
    "食品",
    "吃的",
    "饮料",
    "牛奶",
    "坚果",
    "护肤",
    "口红",
    "洁面",
    "美妆",
    "化妆",
    "面膜",
    "衣服",
    "裤子",
    "裙子",
    "鞋",
    "帽子",
    "服饰",
    "家居",
    "桌子",
    "椅子",
    "床",
    "收纳",
    "窗帘",
]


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
        for word in [
            "推荐",
            "送",
            "礼物",
            "预算",
            "适合",
            "宿舍",
            "通勤",
            "旅行",
            "高颜值",
            "精致",
            "实用",
            *SEMANTIC_CATEGORY_WORDS,
        ]
    )


async def _diverse_hot_products(db: AsyncSession | None, limit: int):
    """宽泛热门推荐按类目各取候选，避免永远返回全局销量前几名。"""
    products = []
    seen_ids = set()
    for category in POPULAR_CATEGORIES:
        for product in await hot_recommender.top_n(db=db, category=category, limit=1):
            if product.product_id in seen_ids:
                continue
            seen_ids.add(product.product_id)
            products.append(product)
            break
        if len(products) >= limit:
            return products

    if len(products) < limit:
        for product in await hot_recommender.top_n(db=db, category="", limit=limit):
            if product.product_id in seen_ids:
                continue
            seen_ids.add(product.product_id)
            products.append(product)
            if len(products) >= limit:
                break
    return products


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
        if req.category:
            products = await hot_recommender.top_n(db=db, category=req.category, limit=req.limit)
            route_reason = "指定类目热门推荐"
        else:
            products = await _diverse_hot_products(db=db, limit=req.limit)
            route_reason = "跨类目热门推荐"
        return RecommendationResult(
            strategy="popular",
            reason="当前需求较宽泛，先为你推荐近期热门商品。",
            products=products,
            debug_info={
                "fallback": False,
                "retrieval_count": len(products),
                "filtered_count": len(products),
                "route_reason": route_reason,
            },
        )

    semantic_result = await llm_recommender.recommend(
        req.conversation_history,
        limit=req.limit,
        db=db,
        slots=req.slots,
    )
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
