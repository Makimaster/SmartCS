"""Agent 编排器测试：用假 LLM 驱动 ReAct 循环，不依赖真实大模型。"""
import pytest

from app.services.agent import orchestrator
from app.services.dialog import session_manager
from app.services.llm.client import llm_client


@pytest.fixture(autouse=True)
def mock_session(monkeypatch):
    """Mock Redis 会话管理，不让它连真实 Redis。"""
    async def fake_history(sid):
        return []
    async def fake_append(sid, r, c):
        pass
    monkeypatch.setattr(session_manager, "get_history", fake_history)
    monkeypatch.setattr(session_manager, "append_turn", fake_append)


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
        return {"products": [{"product_id": 1, "name": "零食", "category": "食品零食"}]}

    monkeypatch.setattr(llm_client, "chat_with_tools", fake_chat)
    monkeypatch.setattr(orchestrator.tool_executor, "execute", fake_execute)

    events = await _collect(orchestrator.run("s1", "有没有零食"))
    types = [event["event"] for event in events]

    assert types.index("token") < types.index("recommend")
    assert types.index("recommend") < types.index("done")
