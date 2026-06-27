"""工具注册表（模块 5.1）。

把各模块能力封装成 LLM 可调用的「工具（Function）」，由编排器驱动调用。
handler 统一签名 (arguments: dict, context: dict) -> Awaitable[dict]：
  - arguments: LLM 解析出的入参
  - context:  {db, session_id, user_id} 运行时上下文
"""
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
import re



@dataclass
class Tool:
    name: str
    description: str
    parameters: dict  # JSON Schema
    handler: Callable[[dict, dict], Awaitable[dict]]


TOOL_REGISTRY: dict[str, Tool] = {}


def register(tool: Tool) -> None:
    TOOL_REGISTRY[tool.name] = tool


def get_tool_specs() -> list[dict]:
    """组装成 OpenAI tools 格式，供 chat_with_tools 使用。"""
    return [
        {
            "type": "function",
            "function": {
                "name": t.name,
                "description": t.description,
                "parameters": t.parameters,
            },
        }
        for t in TOOL_REGISTRY.values()
    ]


# ============================================================================
# 工具实现
# ============================================================================

async def _search_faq(args: dict, ctx: dict) -> dict:
    from app.services.knowledge import retriever
    docs = await retriever.retrieve(args["query"], top_k=args.get("top_k", 5))
    if not docs:
        return {"results": [], "note": "暂无法回答"}
    return {"results": [{"question": d.question, "answer": d.answer, "score": round(d.score, 3)} for d in docs]}


async def _query_order(args: dict, ctx: dict) -> dict:
    from app.services.business import order_service
    db = ctx.get("db")
    if db is None:
        return {"error": "数据库不可用"}
    orders = await order_service.query_by_phone(db, args["phone"])
    return {"orders": orders}


async def _get_order_detail(args: dict, ctx: dict) -> dict:
    from app.services.business import order_service
    db = ctx.get("db")
    if db is None:
        return {"error": "数据库不可用"}
    detail = await order_service.get_detail(db, int(args["order_id"]))
    return detail or {"error": f"订单 {args['order_id']} 不存在"}


async def _track_logistics(args: dict, ctx: dict) -> dict:
    from app.services.business import logistics_service
    db = ctx.get("db")
    if db is None:
        return {"error": "数据库不可用"}
    result = await logistics_service.track(db, int(args["order_id"]))
    return result or {"error": "该订单暂无物流信息"}


async def _create_ticket(args: dict, ctx: dict) -> dict:
    from sqlalchemy import select
    from app.models import Order, User
    from app.services.business import ticket_service
    db = ctx.get("db")
    if db is None:
        return {"error": "数据库不可用"}
    user_id = args.get("user_id") or 0
    # ctx.get("user_id") 是手机号字符串而不是数字 user_id，不能直接赋值
    if isinstance(user_id, str):
        try:
            user_id = int(user_id)
        except (ValueError, TypeError):
            user_id = 0
    if user_id == 0:
        order_id = args.get("order_id")
        if order_id:
            order = (await db.execute(select(Order).where(Order.id == order_id))).scalar_one_or_none()
            if order:
                user_id = order.user_id
    if user_id == 0:
        first_user = (await db.execute(select(User).limit(1))).scalar_one_or_none()
        if first_user:
            user_id = first_user.id
    ticket_id = await ticket_service.create(db, user_id=user_id, type=args.get("type", "complaint"),
                                             description=args.get("description", ""), order_id=args.get("order_id"))
    return {"ticket_id": str(ticket_id), "ticket_number": str(ticket_id), "status": "pending",
            "note": "回复时使用 ticket_number 作为工单号"}


async def _recommend_products(args: dict, ctx: dict) -> dict:
    from app.schemas.recommend import ChatMessage, PersonalizedRequest
    from app.services.recommend import strategies
    query = args["query"]
    history = []
    for message in ctx.get("history") or []:
        role = message.get("role") if isinstance(message, dict) else getattr(message, "role", None)
        content = message.get("content") if isinstance(message, dict) else getattr(message, "content", None)
        if role in {"user", "assistant", "system"} and content:
            history.append(ChatMessage(role=role, content=content))
    history.append(ChatMessage(role="user", content=query))
    slots = _merge_recommend_slots(
        ctx.get("slots") if isinstance(ctx.get("slots"), dict) else {},
        _extract_recommend_slots(query),
        args.get("slots") if isinstance(args.get("slots"), dict) else {},
    )
    req = PersonalizedRequest(
        conversation_history=history,
        current_query=query,
        user_id=ctx.get("user_id"),
        limit=args.get("limit", 5),
        category=slots.get("category"),
        price_min=slots.get("price_min"),
        price_max=slots.get("price_max"),
        slots=slots,
    )
    result = await strategies.recommend(req, ctx.get("db"))
    return result.model_dump()


def _merge_recommend_slots(*slot_sources: dict) -> dict:
    keys = {"product_name", "category", "price_min", "price_max"}
    merged = {key: None for key in keys}
    for source in slot_sources:
        previous_category = merged.get("category")
        source_category = source.get("category")
        source_product_name = source.get("product_name")
        for key in keys:
            value = source.get(key)
            if value is not None and value != "":
                merged[key] = value
        if (
            source_category
            and source_category != previous_category
            and (source_product_name is None or source_product_name == "")
        ):
            merged["product_name"] = None
    return merged


def _extract_recommend_slots(query: str) -> dict:
    """推荐工具内的快速槽位抽取，避免再跑一次 LLM 导致工具超时。"""
    slots: dict = {
        "product_name": None,
        "category": None,
        "price_min": None,
        "price_max": None,
    }

    generic_category_words = {
        "吃的",
        "食品",
        "数码",
        "美妆",
        "化妆",
        "服饰",
        "家居",
        "母婴",
        "运动",
        "户外",
        "奢侈品",
    }
    category_keywords = [
        ("3C数码", ["手机壳", "耳机", "键盘", "手机", "电脑", "充电器", "数码"]),
        ("食品", ["零食", "吃的", "饼干", "夜宵", "食品", "饮料", "牛奶", "坚果"]),
        ("美妆", ["护肤", "口红", "洁面", "美妆", "化妆", "面膜"]),
        ("服饰", ["衣服", "裤子", "裙子", "鞋", "帽子", "服饰"]),
        ("家居", ["家居", "桌子", "椅子", "床", "收纳", "窗帘"]),
        ("母婴", ["母婴", "奶粉", "纸尿裤", "婴儿", "宝宝"]),
        ("运动户外", ["运动", "户外", "露营", "跑步", "冲锋衣", "帐篷"]),
        ("奢侈品", ["奢侈品", "包包", "手表", "珠宝", "香水"]),
    ]
    for category, keywords in category_keywords:
        matched = [word for word in keywords if word in query]
        if matched:
            best_match = max(matched, key=len)
            slots["category"] = category
            if best_match not in generic_category_words:
                slots["product_name"] = best_match
            break

    range_match = re.search(r"(\d+(?:\.\d+)?)\s*[-到至~]\s*(\d+(?:\.\d+)?)", query)
    if range_match:
        low = float(range_match.group(1))
        high = float(range_match.group(2))
        slots["price_min"] = min(low, high)
        slots["price_max"] = max(low, high)
    else:
        number_match = re.search(
            r"(预算|价位|价格)?\s*(\d+(?:\.\d+)?)\s*(?:元|块|预算)?\s*(左右|以内|以下|以上)?",
            query,
        )
        if number_match:
            value = float(number_match.group(2))
            qualifier = number_match.group(3) or ""
            if qualifier in {"以内", "以下"}:
                slots["price_max"] = value
            elif qualifier == "以上":
                slots["price_min"] = value
            elif qualifier == "左右":
                spread = max(50, value * 0.25)
                slots["price_min"] = max(0, value - spread)
                slots["price_max"] = value + spread
            else:
                slots["price_max"] = value

    return slots


async def _escalate_to_human(args: dict, ctx: dict) -> dict:
    return {"escalated": True, "reason": args.get("reason", "用户请求人工客服")}


# ---- 注册所有工具 ----

register(Tool(name="search_faq",
    description="检索 FAQ 知识库，回答产品咨询、退换货政策、物流规则等高频问题。",
    parameters={"type":"object","properties":{"query":{"type":"string","description":"用户问题"}},"required":["query"]},
    handler=_search_faq))
register(Tool(name="query_order",
    description="按用户手机号查询其最近订单（订单号、金额、状态、下单时间）。",
    parameters={"type":"object","properties":{"phone":{"type":"string","description":"用户手机号（11位）"}},"required":["phone"]},
    handler=_query_order))
register(Tool(name="get_order_detail",
    description="【查订单详情】查询指定订单号的完整信息（金额、状态、商品明细）。已知订单号时直接用此工具，不需要先问手机号。",
    parameters={"type":"object","properties":{"order_id":{"type":"integer","description":"订单号"}},"required":["order_id"]},
    handler=_get_order_detail))
register(Tool(name="track_logistics",
    description="按订单号查询物流轨迹（快递公司、运单号、状态、预计送达）。",
    parameters={"type":"object","properties":{"order_id":{"type":"integer","description":"订单号"}},"required":["order_id"]},
    handler=_track_logistics))
register(Tool(name="create_ticket",
    description="【必须调用】为用户创建售后工单。收到退货原因和订单号后必须立即调用此工具，不得跳过。不需要 user_id，系统会自动关联。",
    parameters={"type":"object","properties":{"type":{"type":"string","enum":["return","exchange","refund","complaint"],"description":"工单类型"},"description":{"type":"string","description":"问题描述"},"order_id":{"type":"integer","description":"关联订单号"}},"required":["type","description"]},
    handler=_create_ticket))
register(Tool(name="recommend_products",
    description="根据用户需求推荐商品。用户明确了品类/场景时直接调用；只说「有什么推荐」时可追问品类。",
    parameters={"type":"object","properties":{"query":{"type":"string","description":"推荐需求描述"},"limit":{"type":"integer","description":"返回数量，默认5"}},"required":["query"]},
    handler=_recommend_products))
register(Tool(name="escalate_to_human",
    description="当用户明确要求人工、或情绪强烈不满、或问题无法解决时，转接人工客服。",
    parameters={"type":"object","properties":{"reason":{"type":"string","description":"转人工原因"}},"required":["reason"]},
    handler=_escalate_to_human))
