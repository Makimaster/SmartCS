"""L2 会话理解推荐。"""
import json
import re

from app.schemas.recommend import ChatMessage, NeedTags, RecommendationResult, RecommendedProduct


def categories_mismatch(intent: str | None, products: list[RecommendedProduct]) -> bool:
    """判断产品列表中是否有匹配 intent 类目的商品。"""
    if not intent or not products:
        return False
    return not any(p.category == intent for p in products)
from app.services.llm.client import llm_client
from app.services.recommend.mock_catalog import list_products
from app.services.recommend import product_embedding
from app.services.recommend.scoring import rank_by_tags


NEED_EXTRACTION_PROMPT = """你是 SmartCS 的电商推荐需求理解器。
请从用户最近的对话中提取结构化推荐需求，只输出 JSON。

字段：
- budget_min: 数字或 null
- budget_max: 数字或 null
- gender_target: 字符串或 null
- age_group: 字符串或 null
- style: 字符串或 null
- scenario: 字符串或 null
- category_intent: 字符串或 null
- gift_for: 字符串或 null
- must_have: 字符串数组
- avoid: 字符串数组

规则：
- 不确定的字段输出 null 或空数组。
- 不要编造用户没有表达的预算。
- 用户表达送礼对象时优先写入 gift_for。
- 用户表达宿舍、通勤、旅行、生日、纪念日等上下文时写入 scenario。
"""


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


def _parse_json_response(text: str) -> dict:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    match = re.search(r"```(?:json)?\s*\n?([\s\S]*?)\n?```", text)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    raise ValueError(f"无法解析 LLM 返回的 JSON: {text[:200]}")


def _normalize_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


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
    if any(word in text for word in ["礼物", "送", "生日", "纪念日"]):
        category_intent = "礼品"
    elif any(word in text for word in ["手机壳", "耳机", "键盘", "数码", "手机", "电脑", "充电"]):
        category_intent = "3C数码"
    elif any(word in text for word in ["零食", "饼干", "夜宵", "食品", "吃的", "饮料", "牛奶", "坚果"]):
        category_intent = "食品"
    elif any(word in text for word in ["护肤", "口红", "洁面", "美妆", "化妆", "面膜"]):
        category_intent = "美妆"
    elif any(word in text for word in ["衣服", "裤子", "裙子", "鞋", "帽子", "服饰"]):
        category_intent = "服饰"
    elif any(word in text for word in ["家居", "桌子", "椅子", "床", "收纳", "窗帘"]):
        category_intent = "家居"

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


async def _llm_extract_needs(
    conversation_history: list[ChatMessage | dict],
) -> NeedTags | None:
    messages = [{"role": "system", "content": NEED_EXTRACTION_PROMPT}]
    messages.extend(
        {
            "role": message.get("role", "user") if isinstance(message, dict) else message.role,
            "content": message.get("content", "") if isinstance(message, dict) else message.content,
        }
        for message in conversation_history
    )
    response = await llm_client.chat(
        messages,
        temperature=0.1,
        max_tokens=400,
        response_format={"type": "json_object"},
    )
    parsed = _parse_json_response(response)
    return NeedTags(
        budget_min=_to_float(parsed.get("budget_min")),
        budget_max=_to_float(parsed.get("budget_max")),
        gender_target=parsed.get("gender_target") or None,
        age_group=parsed.get("age_group") or None,
        style=parsed.get("style") or None,
        scenario=parsed.get("scenario") or None,
        category_intent=parsed.get("category_intent") or None,
        gift_for=parsed.get("gift_for") or None,
        must_have=_normalize_list(parsed.get("must_have")),
        avoid=_normalize_list(parsed.get("avoid")),
    )


def _merge_needs(rule_needs: NeedTags, llm_needs: NeedTags | None) -> NeedTags:
    if llm_needs is None:
        return rule_needs
    return NeedTags(
        budget_min=(
            rule_needs.budget_min
            if rule_needs.budget_min is not None
            else llm_needs.budget_min
        ),
        budget_max=(
            rule_needs.budget_max
            if rule_needs.budget_max is not None
            else llm_needs.budget_max
        ),
        gender_target=rule_needs.gender_target or llm_needs.gender_target,
        age_group=rule_needs.age_group or llm_needs.age_group,
        style=rule_needs.style or llm_needs.style,
        scenario=rule_needs.scenario or llm_needs.scenario,
        category_intent=rule_needs.category_intent or llm_needs.category_intent,
        gift_for=rule_needs.gift_for or llm_needs.gift_for,
        must_have=list(dict.fromkeys([*rule_needs.must_have, *llm_needs.must_have])),
        avoid=list(dict.fromkeys([*rule_needs.avoid, *llm_needs.avoid])),
    )


async def extract_needs(conversation_history: list[ChatMessage | dict]) -> NeedTags:
    """规则优先，并用真实 LLM 补充隐含推荐需求。"""
    text = _conversation_text(conversation_history)
    rule_needs = _rule_extract_needs(text)
    try:
        llm_needs = await _llm_extract_needs(conversation_history)
    except Exception:
        llm_needs = None
    return _merge_needs(rule_needs, llm_needs)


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

    # 如果 mock 没有匹配的类目，回退到真 DB 商品表
    if db is not None and (not products or categories_mismatch(needs.category_intent, products)):
        from app.services.recommend.hot_recommender import top_n as hot_top_n
        db_products = await hot_top_n(db=db, category=needs.category_intent or "", limit=limit * 2)
        if db_products:
            products = db_products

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
