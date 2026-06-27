"""推荐策略调度。"""
import re

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.recommend import PersonalizedRequest, RecommendationResult
from app.services.recommend import collaborative, hot_recommender, llm_recommender, user_profile
from app.services.recommend.llm_recommender import _extract_budget
from app.services.recommend.product_matcher import explicit_product_name
from app.services.recommend.taxonomy import POPULAR_CATEGORIES, SEMANTIC_CATEGORY_WORDS

QUERY_CATEGORY_RULES = [
    ("3C数码", ["手机壳", "耳机", "键盘", "数码", "手机", "电脑", "充电"]),
    ("食品", ["零食", "饼干", "夜宵", "食品", "吃的", "饮料", "牛奶", "坚果"]),
    ("美妆", ["护肤", "口红", "洁面", "美妆", "化妆", "面膜"]),
    ("服饰", ["衣服", "裤子", "裙子", "鞋", "帽子", "服饰"]),
    ("家居", ["家居", "桌子", "椅子", "床", "收纳", "窗帘"]),
]


def _history_text(req: PersonalizedRequest) -> str:
    parts = [message.content for message in req.conversation_history]
    if req.current_query:
        parts.append(req.current_query)
    return "\n".join(parts)


def _route_text(req: PersonalizedRequest) -> str:
    if req.current_query:
        return req.current_query
    if not req.conversation_history:
        return ""
    return req.conversation_history[-1].content


def _semantic_history(req: PersonalizedRequest):
    if not req.current_query:
        return req.conversation_history
    return [
        *req.conversation_history,
        type(req.conversation_history[-1])(role="user", content=req.current_query)
        if req.conversation_history
        else {"role": "user", "content": req.current_query},
    ]


def _extract_product_id(text: str) -> int | None:
    match = re.search(
        r"(?:商品|product_id|id|#|这个|这款|该商品)\s*#?(\d{3,})",
        text,
        re.IGNORECASE,
    )
    if not match:
        return None
    return int(match.group(1))


def _recent_product_id(req: PersonalizedRequest) -> int | None:
    product_ids = req.slots.get("recent_product_ids") if isinstance(req.slots, dict) else None
    if not product_ids:
        return None
    try:
        return int(product_ids[0])
    except (TypeError, ValueError):
        return None


def _asks_for_related(text: str) -> bool:
    return any(word in text for word in ["类似", "相关", "搭配", "同款", "买了这个"])


def _asks_for_hot(text: str) -> bool:
    return any(word in text for word in ["热门", "销量", "爆款", "排行榜"])


def _category_from_query(text: str) -> str | None:
    for category, words in QUERY_CATEGORY_RULES:
        if any(word in text for word in words):
            return category
    return None


def _has_semantic_need(text: str) -> bool:
    return any(
        word in text
        for word in [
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


def _continues_semantic_need(text: str, req: PersonalizedRequest) -> bool:
    if not any(word in text for word in ["再", "换", "继续", "还有", "别的", "其他"]):
        return False
    slots = req.slots if isinstance(req.slots, dict) else {}
    def has_value(value):
        return value is not None and value != "" and value != []
    return any(
        has_value(slots.get(key))
        for key in ["category", "product_name", "price_min", "price_max"]
    ) or req.category is not None or req.price_min is not None or req.price_max is not None


def _semantic_slots(req: PersonalizedRequest) -> dict:
    slots = dict(req.slots or {})
    stale_product_name = str(slots.get("product_name") or "")
    for key, value in {
        "category": req.category,
        "price_min": req.price_min,
        "price_max": req.price_max,
    }.items():
        if value is not None and slots.get(key) in {None, ""}:
            slots[key] = value
    query = req.current_query or ""
    current_product_name = explicit_product_name({}, query)
    if current_product_name:
        slots["product_name"] = current_product_name
    if query:
        budget_min, budget_max = _extract_budget(query)
        if budget_min is not None or budget_max is not None:
            slots.pop("price_min", None)
            slots.pop("price_max", None)
            if budget_min is not None:
                slots["price_min"] = budget_min
            if budget_max is not None:
                slots["price_max"] = budget_max
    if query and any(word in query for word in ["不要", "不想要", "别", "换成", "改成"]):
        if (
            stale_product_name
            and stale_product_name in query
            and current_product_name in {"", stale_product_name}
        ):
            slots.pop("product_name", None)
        category_text = query
        for marker in ["换成", "改成"]:
            if marker in query:
                category_text = query.split(marker, 1)[1]
                break
        category = _category_from_query(category_text)
        if category:
            slots["category"] = category
    return slots


def _filter_by_request_price(products: list, req: PersonalizedRequest) -> list:
    filtered = products
    query_min, query_max = _extract_budget(req.current_query or "")
    price_min = req.price_min if req.price_min is not None else query_min
    price_max = req.price_max if req.price_max is not None else query_max
    if price_min is not None:
        filtered = [product for product in filtered if product.price >= price_min]
    if price_max is not None:
        filtered = [product for product in filtered if product.price <= price_max]
    return filtered


async def _diverse_hot_products(
    db: AsyncSession | None,
    limit: int,
    preferred_categories: list[str] | None = None,
):
    """宽泛热门推荐按类目各取候选，避免永远返回全局销量前几名。"""
    products = []
    seen_ids = set()
    categories = []
    for category in [*(preferred_categories or []), *POPULAR_CATEGORIES]:
        if category not in categories:
            categories.append(category)
    for category in categories:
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
    route_text = _route_text(req)
    profile = await user_profile.get_user_profile(db, req.user_id) if db is not None and req.user_id else {}

    if _asks_for_related(route_text):
        product_id = _extract_product_id(route_text) or _extract_product_id(text) or _recent_product_id(req)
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
        return RecommendationResult(
            strategy="collaborative",
            reason="暂时没有找到与当前商品相关的搭配或类似商品。",
            products=[],
            debug_info={
                "fallback": False,
                "retrieval_count": 0,
                "filtered_count": 0,
                "route_reason": "识别到类似款或搭配款需求，但暂无关联商品",
            },
        )

    if _asks_for_hot(route_text) or (
        not _has_semantic_need(route_text)
        and not _continues_semantic_need(route_text, req)
    ):
        hot_category = _category_from_query(route_text) or req.category
        if hot_category:
            products = await hot_recommender.top_n(db=db, category=hot_category, limit=req.limit)
            route_reason = "指定类目热门推荐"
        else:
            preferred_categories = profile.get("preferred_categories") if isinstance(profile, dict) else []
            products = await _diverse_hot_products(
                db=db,
                limit=req.limit,
                preferred_categories=preferred_categories,
            )
            route_reason = "用户画像偏好类目热门推荐" if preferred_categories else "跨类目热门推荐"
        products = _filter_by_request_price(products, req)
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
        _semantic_history(req),
        limit=req.limit,
        db=db,
        slots=_semantic_slots(req),
        profile=profile,
        config=req.strategy_config,
    )
    if semantic_result.products or semantic_result.alternatives:
        return semantic_result

    return RecommendationResult(
        strategy="semantic",
        reason="暂时没有找到完全匹配当前需求的商品，您可以换个品类、场景或预算再试。",
        need_tags=semantic_result.need_tags,
        products=[],
        debug_info={
            "fallback": False,
            "retrieval_count": 0,
            "filtered_count": 0,
            "route_reason": (
                "语义推荐为空，配置禁止热门回退"
                if req.strategy_config.fallback_strategy == "none"
                else "语义推荐为空，明确需求不回退热门"
            ),
        },
    )
