"""Agent 编排器测试：用假 LLM 驱动 ReAct 循环，不依赖真实大模型。"""
import json

import pytest

from app.services.agent import orchestrator
from app.services.dialog import session_manager
from app.services.llm.client import llm_client


@pytest.fixture(autouse=True)
def mock_session(monkeypatch):
    """Mock Redis 会话管理，不让它连真实 Redis。"""
    state = {"context": {}, "slots": {}}

    async def fake_history(sid):
        return []

    async def fake_append(sid, r, c):
        pass

    async def fake_get_session(sid):
        return state

    async def fake_update_context(sid, **kwargs):
        state["context"].update(kwargs)

    async def fake_update_slots(sid, new_slots):
        state["slots"].update({k: v for k, v in new_slots.items() if v is not None})

    monkeypatch.setattr(session_manager, "get_history", fake_history)
    monkeypatch.setattr(session_manager, "append_turn", fake_append)
    monkeypatch.setattr(session_manager, "get_session", fake_get_session)
    monkeypatch.setattr(session_manager, "update_context", fake_update_context)
    monkeypatch.setattr(session_manager, "update_slots", fake_update_slots)
    return state


# ── 假 LLM 返回结构 ──
class _FakeFunc:
    def __init__(self, name, arguments):
        self.name = name
        self.arguments = arguments


class _FakeToolCall:
    def __init__(self, id, name, arguments):
        self.id = id
        self.type = "function"
        self.function = _FakeFunc(name, arguments)


class _FakeMessage:
    def __init__(self, content=None, tool_calls=None):
        self.content = content
        self.tool_calls = tool_calls


async def _collect(gen):
    return [ev async for ev in gen]


async def test_degraded_mode_without_llm(monkeypatch):
    """未配置 LLM 时返回降级提示 + done。"""
    monkeypatch.setattr(llm_client, "is_configured", lambda: False)
    events = await _collect(orchestrator.run("s1", "你好"))
    assert events[-1]["event"] == "done"
    assert any(e["event"] == "token" for e in events)


async def test_simple_answer_no_tools(monkeypatch):
    """LLM 直接回复（无工具调用）。"""
    monkeypatch.setattr(llm_client, "is_configured", lambda: True)

    async def fake_chat(messages, tools, temperature=None):
        return _FakeMessage(content="你好，有什么可以帮您？")

    monkeypatch.setattr(llm_client, "chat_with_tools", fake_chat)
    events = await _collect(orchestrator.run("s1", "你好"))
    tokens = "".join(e["data"] for e in events if e["event"] == "token")
    assert "有什么可以帮您" in tokens
    assert events[-1]["event"] == "done"


async def test_react_loop_with_tool_call(monkeypatch):
    """完整一轮 ReAct：先调工具，再给出最终回复。"""
    monkeypatch.setattr(llm_client, "is_configured", lambda: True)
    state = {"n": 0}

    async def fake_chat(messages, tools, temperature=None):
        state["n"] += 1
        if state["n"] == 1:
            return _FakeMessage(
                content=None,
                tool_calls=[_FakeToolCall("c1", "escalate_to_human", '{"reason":"用户要求"}')],
            )
        # 第二轮：工具结果已回灌，给最终答复
        return _FakeMessage(content="已为您转接人工客服。")

    monkeypatch.setattr(llm_client, "chat_with_tools", fake_chat)
    events = await _collect(orchestrator.run("s1", "我要转人工"))
    types = [e["event"] for e in events]

    assert "tool_call" in types
    assert "escalate" in types
    assert types[-1] == "done"
    assert state["n"] == 2  # 调了两次 LLM（工具 → 最终回复）


async def test_recommend_event_after_final_tokens(monkeypatch):
    """推荐卡片在最终回复文本之后推送，避免 UI 先跳商品再出回答。"""
    monkeypatch.setattr(llm_client, "is_configured", lambda: True)
    state = {"n": 0}

    async def fake_chat(messages, tools, temperature=None):
        state["n"] += 1
        if state["n"] == 1:
            return _FakeMessage(
                content=None,
                tool_calls=[_FakeToolCall("c1", "recommend_products", '{"query":"有没有零食","limit":2}')],
            )
        return _FakeMessage(content="给你挑了几款零食。")

    async def fake_execute(name, args, ctx):
        return {
            "request_id": "rec_test_001",
            "products": [{"product_id": 1, "name": "零食", "category": "食品零食"}],
        }

    monkeypatch.setattr(llm_client, "chat_with_tools", fake_chat)
    monkeypatch.setattr(orchestrator.tool_executor, "execute", fake_execute)

    events = await _collect(orchestrator.run("s1", "有没有零食"))
    types = [event["event"] for event in events]

    assert types.index("token") < types.index("recommend")
    assert types.index("recommend") < types.index("done")
    recommend_payload = json.loads(next(e["data"] for e in events if e["event"] == "recommend"))
    assert recommend_payload["request_id"] == "rec_test_001"


async def test_recommend_event_emits_alternatives_without_products(monkeypatch):
    """严格匹配为空但有替代建议时，仍应推送 recommend 事件给前端。"""
    monkeypatch.setattr(llm_client, "is_configured", lambda: True)
    state = {"n": 0}

    async def fake_chat(messages, tools, temperature=None):
        state["n"] += 1
        if state["n"] == 1:
            return _FakeMessage(
                content=None,
                tool_calls=[_FakeToolCall("c1", "recommend_products", '{"query":"推荐手机","limit":2}')],
            )
        return _FakeMessage(content="暂时没有完全匹配的手机商品，给你几个替代方向。")

    async def fake_execute(name, args, ctx):
        return {
            "request_id": "rec_alt_001",
            "products": [],
            "alternatives": [{"product_id": 1, "name": "手机壳", "category": "3C数码"}],
        }

    monkeypatch.setattr(llm_client, "chat_with_tools", fake_chat)
    monkeypatch.setattr(orchestrator.tool_executor, "execute", fake_execute)

    events = await _collect(orchestrator.run("s1", "推荐手机"))
    recommend_payload = json.loads(next(e["data"] for e in events if e["event"] == "recommend"))

    assert recommend_payload["request_id"] == "rec_alt_001"
    assert recommend_payload["products"] == []
    assert recommend_payload["alternatives"][0]["product_id"] == 1


async def test_broad_recommend_question_sets_pending_state(monkeypatch, mock_session):
    """泛推荐被追问后，后端显式记录推荐追问状态，而不是只靠 LLM 历史理解。"""
    monkeypatch.setattr(llm_client, "is_configured", lambda: True)

    async def fake_chat(messages, tools, temperature=None):
        return _FakeMessage(content="请问您想要什么类型或场景的商品？")

    monkeypatch.setattr(llm_client, "chat_with_tools", fake_chat)

    events = await _collect(orchestrator.run("s1", "我想要推荐商品"))
    tokens = "".join(e["data"] for e in events if e["event"] == "token")

    assert "什么类型" in tokens
    assert mock_session["context"]["pending_intent"] == "PRODUCT_RECOMMEND"
    assert mock_session["context"]["pending_tool"] == "recommend_products"


async def test_pending_recommend_followup_calls_tool_without_llm_reroute(monkeypatch, mock_session):
    """用户补充任意推荐条件时，pending 状态直接驱动推荐工具，不依赖关键词命中。"""
    monkeypatch.setattr(llm_client, "is_configured", lambda: True)
    mock_session["context"].update({
        "pending_intent": "PRODUCT_RECOMMEND",
        "pending_tool": "recommend_products",
    })
    called = {}

    async def fake_chat(messages, tools, temperature=None):
        raise AssertionError("pending 推荐续问不应再依赖 LLM 选择工具")

    async def fake_execute(name, args, ctx):
        called["name"] = name
        called["args"] = args
        return {"products": [{"product_id": 7, "name": "办公室下午茶套装"}]}

    monkeypatch.setattr(llm_client, "chat_with_tools", fake_chat)
    monkeypatch.setattr(orchestrator.tool_executor, "execute", fake_execute)

    events = await _collect(orchestrator.run("s1", "办公室下午茶套装"))
    tokens = "".join(e["data"] for e in events if e["event"] == "token")

    assert called["name"] == "recommend_products"
    assert called["args"]["query"] == "办公室下午茶套装"
    assert "为您找到" in tokens
    assert any(e["event"] == "recommend" for e in events)
    assert mock_session["context"]["pending_intent"] is None


async def test_pending_recommend_followup_fills_and_passes_slots(monkeypatch, mock_session):
    """推荐追问补充轮使用 intent_router 槽位，不靠推荐工具关键词兜底。"""
    from app.services.dialog import intent_router
    from app.services.dialog.intents import Intent

    monkeypatch.setattr(llm_client, "is_configured", lambda: True)
    mock_session["context"].update({
        "pending_intent": "PRODUCT_RECOMMEND",
        "pending_tool": "recommend_products",
    })
    called = {}

    async def fake_chat(messages, tools, temperature=None):
        raise AssertionError("pending 推荐续问不应再依赖 LLM 选择工具")

    async def fake_fill_slots(message, intent, history=None):
        called["fill_slots"] = (message, intent, history)
        return {
            "category": "食品",
            "product_name": "零食",
            "price_min": None,
            "price_max": None,
        }

    async def fake_execute(name, args, ctx):
        called["execute"] = (name, args, ctx)
        return {"products": [{"product_id": 8, "name": "坚果礼盒"}]}

    monkeypatch.setattr(llm_client, "chat_with_tools", fake_chat)
    monkeypatch.setattr(intent_router, "fill_slots", fake_fill_slots)
    monkeypatch.setattr(orchestrator.tool_executor, "execute", fake_execute)

    await _collect(orchestrator.run("s1", "零食"))

    assert called["fill_slots"][0] == "零食"
    assert called["fill_slots"][1] == Intent.PRODUCT_RECOMMEND
    assert called["execute"][1]["slots"]["category"] == "食品"
    assert called["execute"][1]["slots"]["product_name"] == "零食"
    assert called["execute"][2]["slots"]["category"] == "食品"
    assert mock_session["slots"]["category"] == "食品"


async def test_pending_recommend_allows_topic_switch(monkeypatch, mock_session):
    """pending 推荐不应吞掉明显切换到订单/售后/物流的用户请求。"""
    monkeypatch.setattr(llm_client, "is_configured", lambda: True)
    mock_session["context"].update({
        "pending_intent": "PRODUCT_RECOMMEND",
        "pending_tool": "recommend_products",
    })
    state = {"chat_called": False}

    async def fake_chat(messages, tools, temperature=None):
        state["chat_called"] = True
        return _FakeMessage(content="请提供订单号，我来帮您查询。")

    async def fake_execute(name, args, ctx):
        raise AssertionError("明显切换话题时不应继续调用推荐工具")

    monkeypatch.setattr(llm_client, "chat_with_tools", fake_chat)
    monkeypatch.setattr(orchestrator.tool_executor, "execute", fake_execute)

    events = await _collect(orchestrator.run("s1", "我想查一下订单"))
    tokens = "".join(e["data"] for e in events if e["event"] == "token")

    assert state["chat_called"] is True
    assert "订单号" in tokens
    assert mock_session["context"]["pending_intent"] is None
