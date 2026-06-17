"""L2 会话理解推荐。

当前迭代采用规则优先的需求提取和 Mock 商品检索，避免 LLM 未接入时阻塞演示。
"""
import re

from app.schemas.recommend import ChatMessage, NeedTags, RecommendationResult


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

    number_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:元|块|预算)?\s*(左右|以内|以下|以上)?", text)
    if not number_match:
        return None, None

    value = float(number_match.group(1))
    qualifier = number_match.group(2) or ""
    if qualifier in {"以内", "以下"}:
        return None, value
    if qualifier == "以上":
        return value, None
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


async def recommend(conversation_history: list[ChatMessage | dict], limit: int = 5) -> RecommendationResult:
    """语义推荐主入口。Task 6 会补齐完整链路。"""
    needs = await extract_needs(conversation_history)
    return RecommendationResult(
        strategy="semantic",
        reason="已提取用户需求，语义推荐链路将在下一任务返回商品。",
        need_tags=needs,
        products=[],
    )
