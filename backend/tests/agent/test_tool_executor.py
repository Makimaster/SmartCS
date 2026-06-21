"""工具调度器测试。"""
import asyncio

import pytest

from app.services.agent import tool_executor
from app.services.agent.tool_registry import TOOL_REGISTRY, Tool


@pytest.fixture
def dummy_tools():
    async def ok_handler(args, ctx):
        return {"echo": args.get("x")}

    async def boom_handler(args, ctx):
        raise RuntimeError("炸了")

    async def slow_handler(args, ctx):
        await asyncio.sleep(30)
        return {}

    TOOL_REGISTRY["_t_ok"] = Tool("_t_ok", "", {}, ok_handler)
    TOOL_REGISTRY["_t_boom"] = Tool("_t_boom", "", {}, boom_handler)
    TOOL_REGISTRY["_t_slow"] = Tool("_t_slow", "", {}, slow_handler)
    yield
    for k in ("_t_ok", "_t_boom", "_t_slow"):
        TOOL_REGISTRY.pop(k, None)


async def test_execute_success(dummy_tools):
    result = await tool_executor.execute("_t_ok", {"x": 42}, {})
    assert result == {"echo": 42}


async def test_execute_unknown_tool():
    result = await tool_executor.execute("不存在", {}, {})
    assert "未知工具" in result["error"]


async def test_execute_exception_returns_error(dummy_tools):
    result = await tool_executor.execute("_t_boom", {}, {})
    assert "error" in result and "炸了" in result["error"]


async def test_execute_timeout(dummy_tools, monkeypatch):
    monkeypatch.setattr(tool_executor, "TOOL_TIMEOUT_SECONDS", 0.05)
    result = await tool_executor.execute("_t_slow", {}, {})
    assert "超时" in result["error"]
