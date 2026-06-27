"""基于意图槽位的语义推荐。"""
import re

from sqlalchemy import select

from app.models.product import Product
from app.schemas.recommend import (
    ChatMessage,
    NeedTags,
    RecommendationResult,
    RecommendedProduct,
    RecommendationStrategyConfig,
)


DB_CATEGORY_ALIASES = {
    "3C": "3C数码",
    "数码": "3C数码",
    "食品零食": "食品",
    "家居百货": "家居",
    "美妆护肤": "美妆",
    "服饰配件": "服饰",
}
VIRTUAL_CATEGORY_INTENTS = {"礼品"}
CATEGORY_EQUIVALENTS = {
    "3C数码": {"3C", "数码", "3C数码"},
    "食品": {"食品", "食品零食", "零食"},
    "家居": {"家居", "家居百货"},
    "美妆": {"美妆", "美妆护肤"},
    "服饰": {"服饰", "服饰配件"},
}
PRODUCT_KEYWORDS = [
    "智能手机",
    "手机",
    "蓝牙耳机",
    "耳机",
    "充电器",
    "手机壳",
    "笔记本电脑",
    "电脑",
    "键盘",
    "零食",
    "坚果",
    "饼干",
    "口红",
    "面膜",
    "护肤",
    "香水",
    "衣服",
    "鞋",
    "奶粉",
    "纸尿裤",
]
EXPLICIT_PRODUCT_KEYWORDS = [
    "智能手机",
    "手机",
    "蓝牙耳机",
    "耳机",
    "充电器",
    "手机壳",
    "笔记本电脑",
    "电脑",
    "键盘",
    "口红",
    "面膜",
    "香水",
    "奶粉",
    "纸尿裤",
]


def categories_mismatch(intent: str | None, products: list[RecommendedProduct]) -> bool:
    """判断产品列表中是否有匹配 intent 类目的商品。"""
    if not intent or not products:
        return False
    return not any(p.category == intent for p in products)


def _db_category(category: str | None) -> str:
    if not category:
        return ""
    if category in VIRTUAL_CATEGORY_INTENTS:
        return ""
    return DB_CATEGORY_ALIASES.get(category, category)


def _category_family(category: str | None) -> set[str]:
    if not category:
        return set()
    normalized = _db_category(category)
    for family in CATEGORY_EQUIVALENTS.values():
        if category in family or normalized in family:
            return family
    return {category, normalized}
from app.services.recommend import product_embedding
from app.services.recommend.scoring import rank_by_tags


def _conversation_text(conversation_history: list[ChatMessage | dict]) -> str:
    contents: list[str] = []
    for message in conversation_history:
        if isinstance(message, dict):
            content = str(message.get("content", ""))
        else:
            content = message.content
        if content:
            contents.append(content)
    return "\n".join(contents)


def _extract_budget(text: str) -> tuple[float | None, float | None]:
    range_match = re.search(r"(\d+(?:\.\d+)?)\s*[-到至~]\s*(\d+(?:\.\d+)?)", text)
    if range_match:
        low = float(range_match.group(1))
        high = float(range_match.group(2))
        return min(low, high), max(low, high)

    number_match = re.search(
        r"(预算|价位|价格)?\s*(\d+(?:\.\d+)?)\s*(?:元|块|预算)?\s*(左右|以内|以下|以上)?",
        text,
    )
    if not number_match:
        return None, None

    prefix = number_match.group(1) or ""
    value = float(number_match.group(2))
    qualifier = number_match.group(3) or ""
    if qualifier in {"以内", "以下"}:
        return None, value
    if qualifier == "以上":
        return value, None
    if qualifier == "左右":
        spread = max(50, value * 0.25)
        return max(0, value - spread), value + spread
    if prefix:
        return None, value
    spread = max(50, value * 0.25)
    return max(0, value - spread), value + spread


def _to_float(value: object) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _rule_extract_needs(text: str) -> NeedTags:
    budget_min, budget_max = _extract_budget(text)

    gift_for = None
    if "女朋友" in text or "女友" in text:
        gift_for = "女朋友"
    elif "男朋友" in text or "男友" in text:
        gift_for = "男朋友"
    elif "爸爸" in text or "父亲" in text:
        gift_for = "爸爸"
    elif "妈妈" in text or "母亲" in text:
        gift_for = "妈妈"
    elif "长辈" in text:
        gift_for = "长辈"

    scenario = None
    if any(word in text for word in ["送", "礼物", "生日", "纪念日", "节日"]):
        scenario = "送礼"
    if "宿舍" in text:
        scenario = "宿舍"
    elif "通勤" in text:
        scenario = "通勤"
    elif "旅行" in text:
        scenario = "旅行"

    style = None
    for word in ["精致", "实用", "高颜值", "小众", "治愈", "平价"]:
        if word in text:
            style = word
            break

    age_group = "学生党" if "学生" in text or "学生党" in text else None

    category_intent = None
    if any(word in text for word in ["手机壳", "耳机", "键盘", "数码", "手机", "电脑", "充电"]):
        category_intent = "3C数码"
    elif any(word in text for word in ["零食", "饼干", "夜宵", "食品", "吃的", "饮料", "牛奶", "坚果"]):
        category_intent = "食品零食"
    elif any(word in text for word in ["护肤", "口红", "洁面", "美妆", "化妆", "面膜"]):
        category_intent = "美妆护肤"
    elif any(word in text for word in ["衣服", "裤子", "裙子", "鞋", "帽子", "服饰"]):
        category_intent = "服饰配件"
    elif any(word in text for word in ["家居", "桌子", "椅子", "床", "收纳", "窗帘"]):
        category_intent = "家居百货"
    elif any(word in text for word in ["礼物", "送", "生日", "纪念日"]):
        category_intent = "礼品"

    must_have: list[str] = []
    if re.search(r"\d+以内", text) or "便宜" in text or "平价" in text:
        must_have.append("平价")
    if "高颜值" in text:
        must_have.append("高颜值")
    if "好物" in text:
        must_have.append("实用")

    avoid: list[str] = []
    for match in re.finditer(r"(?:不要|不想要|别|避免|排除)([^，。,.、；;]+)", text):
        phrase = match.group(1).strip()
        for term in ["口红", "耳机", "手机壳", "零食", "实用", "太实用", "便宜", "平价"]:
            if term in phrase:
                normalized = "实用" if term == "太实用" else term
                if normalized not in avoid:
                    avoid.append(normalized)

    if style in avoid:
        style = None
    if any(term in avoid for term in ["便宜", "平价"]):
        must_have = [term for term in must_have if term != "平价"]

    return NeedTags(
        budget_min=budget_min,
        budget_max=budget_max,
        age_group=age_group,
        style=style,
        scenario=scenario,
        category_intent=category_intent,
        gift_for=gift_for,
        must_have=must_have,
        avoid=avoid,
    )


def _normalize_category(category: object) -> str | None:
    if category is None or category == "":
        return None
    return DB_CATEGORY_ALIASES.get(str(category).strip(), str(category).strip())


def _needs_from_slots(slots: dict | None, fallback_text: str) -> NeedTags:
    slots = slots or {}
    rule_needs = _rule_extract_needs(fallback_text)
    category = _normalize_category(slots.get("category")) or rule_needs.category_intent
    product_name = str(slots.get("product_name") or "").strip()
    if product_name and not category:
        category = _rule_extract_needs(product_name).category_intent
    budget_min = _to_float(slots.get("price_min"))
    budget_max = _to_float(slots.get("price_max"))

    return NeedTags(
        budget_min=(
            budget_min
            if budget_min is not None
            else rule_needs.budget_min
        ),
        budget_max=(
            budget_max
            if budget_max is not None
            else rule_needs.budget_max
        ),
        gender_target=rule_needs.gender_target,
        age_group=rule_needs.age_group,
        style=rule_needs.style,
        scenario=rule_needs.scenario,
        category_intent=category,
        gift_for=rule_needs.gift_for,
        must_have=rule_needs.must_have,
        avoid=rule_needs.avoid,
    )


def _product_name_from_slots(slots: dict | None) -> str:
    if not slots:
        return ""
    return str(slots.get("product_name") or "").strip()


def _explicit_product_name(slots: dict | None, text: str) -> str:
    product_name = _product_name_from_slots(slots)
    if product_name:
        return product_name
    matches = [word for word in EXPLICIT_PRODUCT_KEYWORDS if word in text]
    if not matches:
        return ""
    return max(matches, key=len)


def _db_product_to_recommended(product: Product, score: float, reason: str) -> RecommendedProduct:
    return RecommendedProduct(
        product_id=product.id,
        name=product.name,
        category=product.category,
        price=float(product.price),
        description=product.description or "",
        tags=[],
        image_url=product.image_url,
        stock=product.stock,
        score=score,
        reason=reason,
    )


def _keyword_score(product: Product, query_terms: list[str]) -> float:
    text = f"{product.name} {product.category} {product.description or ''}"
    score = 0.0
    for term in query_terms:
        if not term:
            continue
        if term in product.name:
            score += 5.0
        elif term in text:
            score += 2.0
    return score


async def _recall_db_products(
    db: object,
    needs: NeedTags,
    product_name: str,
    text: str,
    limit: int,
) -> list[RecommendedProduct]:
    statement = select(Product)
    category = _db_category(needs.category_intent)
    if category:
        statement = statement.where(Product.category == category)
    statement = statement.where(Product.stock > 0).limit(max(limit * 5, 20))
    try:
        result = await db.execute(statement)
    except Exception:
        return []

    products = list(result.scalars().all())
    query_terms = []
    if product_name:
        query_terms.append(product_name)
    query_terms.extend(
        term for term in PRODUCT_KEYWORDS
        if term in text and term not in query_terms
    )
    query_terms.extend(
        term for term in [
            needs.scenario,
            needs.style,
            needs.gift_for,
            *needs.must_have,
        ]
        if term and term not in query_terms
    )

    recalled = []
    for product in products:
        score = _keyword_score(product, query_terms)
        if query_terms and score <= 0:
            continue
        recalled.append(
            _db_product_to_recommended(
                product,
                score=score,
                reason="来自真实商品表关键词召回。",
            )
        )

    recalled.sort(key=lambda product: (product.score, -product.price), reverse=True)
    return recalled[:limit]


async def extract_needs(conversation_history: list[ChatMessage | dict]) -> NeedTags:
    """兼容旧调用：只做轻量规则抽取，不再调用推荐模块内部 LLM。"""
    text = _conversation_text(conversation_history)
    return _needs_from_slots({}, text)


def _build_search_query(text: str, needs: NeedTags) -> str:
    parts = [
        text,
        needs.category_intent or "",
        needs.scenario or "",
        needs.style or "",
        needs.gift_for or "",
        " ".join(needs.must_have),
    ]
    return " ".join(part for part in parts if part).strip()


def _filter_by_product_name(
    products: list[RecommendedProduct],
    product_name: str,
) -> list[RecommendedProduct]:
    if not product_name:
        return products

    name_matches = [
        product for product in products
        if product_name in product.name
    ]
    if name_matches:
        strict_matches = [
            product for product in name_matches
            if _is_strong_product_object_match(product, product_name)
        ]
        return strict_matches

    text_matches = [
        product for product in products
        if product_name in product.description
    ]
    return text_matches


def _is_strong_product_object_match(product: RecommendedProduct, product_name: str) -> bool:
    if product.name == product_name or product.name.endswith(product_name):
        return True
    return product_name in product.tags


def _filter_by_category(
    products: list[RecommendedProduct],
    category: str | None,
) -> list[RecommendedProduct]:
    if not category or category in VIRTUAL_CATEGORY_INTENTS:
        return products
    allowed = _category_family(category)
    return [
        product for product in products
        if product.category in allowed or _db_category(product.category) in allowed
    ]


def _alternative_products(products: list[RecommendedProduct], limit: int) -> list[RecommendedProduct]:
    alternatives = []
    for product in products[:limit]:
        alternatives.append(
            product.model_copy(
                update={
                    "reason": product.reason or "未完全命中当前明确需求，可作为替代方向参考。"
                }
            )
        )
    return alternatives


def _empty_explicit_product_result(
    needs: NeedTags,
    alternatives: list[RecommendedProduct] | None = None,
) -> RecommendationResult:
    return RecommendationResult(
        strategy="semantic",
        reason="暂时没有找到与明确商品需求完全匹配的商品，已为你保留可参考的替代方向。",
        need_tags=needs,
        products=[],
        alternatives=alternatives or [],
        debug_info={
            "fallback": False,
            "retrieval_count": 0,
            "filtered_count": 0,
            "route_reason": "显式商品对象未命中，拒绝返回不相关商品",
        },
    )


def _empty_explicit_category_result(
    needs: NeedTags,
    alternatives: list[RecommendedProduct] | None = None,
) -> RecommendationResult:
    return RecommendationResult(
        strategy="semantic",
        reason="暂时没有找到与明确品类匹配的商品，已为你保留可参考的替代方向。",
        need_tags=needs,
        products=[],
        alternatives=alternatives or [],
        debug_info={
            "fallback": False,
            "retrieval_count": 0,
            "filtered_count": 0,
            "route_reason": "显式品类未命中，拒绝返回跨品类商品",
        },
    )


async def recommend(
    conversation_history: list[ChatMessage | dict],
    limit: int = 5,
    db: object | None = None,
    slots: dict | None = None,
    profile: dict | None = None,
    config: RecommendationStrategyConfig | None = None,
) -> RecommendationResult:
    """基于会话需求标签返回语义推荐结果。"""
    config = config or RecommendationStrategyConfig()
    text = _conversation_text(conversation_history)
    needs = _needs_from_slots(slots, text)
    product_name = _explicit_product_name(slots, text)
    if db is not None:
        query = _build_search_query(text, needs)
        try:
            vector_products = await product_embedding.search_products(
                query=query,
                limit=limit,
                category=_db_category(needs.category_intent) or None,
            )
        except Exception:
            vector_products = []
        if vector_products:
            filtered_products = _filter_by_product_name(vector_products, product_name)
            if product_name and not filtered_products:
                return _empty_explicit_product_result(
                    needs,
                    _alternative_products(vector_products, limit),
                )
            filtered_products = _filter_by_category(filtered_products, needs.category_intent)
            if needs.category_intent and not filtered_products and needs.category_intent not in VIRTUAL_CATEGORY_INTENTS:
                return _empty_explicit_category_result(
                    needs,
                    _alternative_products(vector_products, limit),
                )
            filtered_products = [
                product.model_copy(update={"score": max(product.score, 1000)})
                for product in filtered_products
            ]
            route_reason = "Milvus 商品向量语义召回"
            retrieval_count = len(vector_products)
            filtered_products = rank_by_tags(
                filtered_products,
                needs,
                limit=limit,
                profile=profile,
                config=config,
            )
            return RecommendationResult(
                strategy="semantic",
                reason="根据你的自然语言需求，我优先从真实商品向量库召回语义相近商品。",
                need_tags=needs,
                products=[
                    product.model_copy(
                        update={
                            "reason": product.reason or "与当前需求语义相似，来自商品向量库召回。"
                        }
                    )
                    for product in filtered_products
                ],
                debug_info={
                    "fallback": False,
                    "retrieval_count": retrieval_count,
                    "filtered_count": len(filtered_products),
                    "route_reason": route_reason,
                },
            )

        # 向量检索不可用或为空时，只降级到真实商品表关键词召回，不调用热门推荐兜底。
        db_products = await _recall_db_products(
            db=db,
            needs=needs,
            product_name=product_name,
            text=text,
            limit=limit * 2,
        )
        route_reason = "真实商品表关键词召回"
        if db_products:
            products = _filter_by_product_name(db_products, product_name)
            if product_name and not products:
                return _empty_explicit_product_result(
                    needs,
                    _alternative_products(db_products, limit),
                )
            products = _filter_by_category(products, needs.category_intent)
            if needs.category_intent and not products and needs.category_intent not in VIRTUAL_CATEGORY_INTENTS:
                return _empty_explicit_category_result(
                    needs,
                    _alternative_products(db_products, limit),
                )
        else:
            if product_name:
                return _empty_explicit_product_result(needs)
            products = []
    else:
        return RecommendationResult(
            strategy="semantic",
            reason="当前没有可用的真实商品源，暂时无法给出商品推荐。",
            need_tags=needs,
            products=[],
            debug_info={
                "fallback": False,
                "retrieval_count": 0,
                "filtered_count": 0,
                "route_reason": "用户需求可结构化，但缺少真实商品源",
            },
        )

    ranked = rank_by_tags(products, needs, limit=limit, profile=profile, config=config)
    reason = "根据你的需求，我优先匹配了预算、场景、对象和风格都更接近的商品。"
    if needs.gift_for and needs.budget_max:
        reason = f"根据你给出的预算和送{needs.gift_for}的场景，我优先推荐匹配度更高的商品。"
    elif needs.scenario:
        reason = f"根据你提到的{needs.scenario}场景，我优先推荐更贴合使用场景的商品。"

    products_with_reasons = []
    for product in ranked:
        reason_parts = []
        if needs.budget_max is not None and product.price <= needs.budget_max:
            reason_parts.append("价格符合预算")
        if needs.style and needs.style in " ".join(product.tags):
            reason_parts.append(f"风格偏{needs.style}")
        if needs.scenario and needs.scenario in " ".join(product.tags):
            reason_parts.append(f"适合{needs.scenario}场景")
        if needs.gift_for and any(tag in product.tags for tag in ["送女友", "送男友", "长辈"]):
            reason_parts.append("送礼属性明确")
        product_reason = "，".join(reason_parts) or "与当前需求标签匹配度较高"
        products_with_reasons.append(product.model_copy(update={"reason": product_reason}))

    return RecommendationResult(
        strategy="semantic",
        reason=reason,
        need_tags=needs,
        products=products_with_reasons,
        debug_info={
            "fallback": False,
            "retrieval_count": len(products),
            "filtered_count": len(products_with_reasons),
            "route_reason": route_reason,
        },
    )
