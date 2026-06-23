"""L2 会话理解推荐。

当前迭代采用规则优先的需求提取和 Mock 商品检索，避免 LLM 未接入时阻塞演示。
"""
import re

from app.schemas.recommend import ChatMessage, NeedTags, RecommendationResult
from app.services.recommend.mock_catalog import list_products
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


async def extract_needs(conversation_history: list[ChatMessage | dict]) -> NeedTags:
    """从会话中提取推荐需求标签。"""
    text = _conversation_text(conversation_history)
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
    if any(word in text for word in ["礼物", "送", "生日", "纪念日"]):
        category_intent = "礼品"
    elif any(word in text for word in ["手机壳", "耳机", "键盘", "数码"]):
        category_intent = "3C数码"
    elif any(word in text for word in ["零食", "饼干", "夜宵"]):
        category_intent = "食品零食"
    elif any(word in text for word in ["护肤", "口红", "洁面"]):
        category_intent = "美妆护肤"

    must_have: list[str] = []
    if re.search(r"\d+以内", text) or "便宜" in text or "平价" in text:
        must_have.append("平价")
    if "高颜值" in text:
        must_have.append("高颜值")
    if "好物" in text:
        must_have.append("实用")

    return NeedTags(
        budget_min=budget_min,
        budget_max=budget_max,
        age_group=age_group,
        style=style,
        scenario=scenario,
        category_intent=category_intent,
        gift_for=gift_for,
        must_have=must_have,
    )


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


async def recommend(
    conversation_history: list[ChatMessage | dict],
    limit: int = 5,
    db: object | None = None,
) -> RecommendationResult:
    """基于会话需求标签返回语义推荐结果。"""
    text = _conversation_text(conversation_history)
    needs = await extract_needs(conversation_history)
    if db is not None:
        query = _build_search_query(text, needs)
        vector_products = await product_embedding.search_products(
            query=query,
            limit=limit,
            category=needs.category_intent,
        )
        if vector_products:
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
                    for product in vector_products
                ],
                debug_info={
                    "fallback": False,
                    "retrieval_count": len(vector_products),
                    "filtered_count": len(vector_products),
                    "route_reason": "Milvus 商品向量语义召回",
                },
            )

    products = list_products(category=needs.category_intent)
    if not products:
        products = list_products()

    ranked = rank_by_tags(products, needs, limit=limit)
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
            "route_reason": "用户需求可结构化，使用语义推荐",
        },
    )
