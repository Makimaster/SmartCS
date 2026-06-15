"""Agent 编排器（模块 5.1，组长核心模块）。

基于 ReAct（Reasoning + Acting）：LLM 推理 -> 选择工具 -> 执行 -> 观察 -> 再推理，
直到产出最终回复。通过异步生成器把过程以 SSE 事件流式吐给 api/chat.py。
"""
from collections.abc import AsyncGenerator


async def run(
    session_id: str, message: str, user_id: str | None = None
) -> AsyncGenerator[dict, None]:
    """Agent 主循环，yield SSE 事件。

    事件: {"event": "thinking|tool_call|token|recommend|escalate|done", "data": ...}
    流程串联：session_manager -> intent_router -> ReAct(tool calling) -> 回复 + 落库。
    TODO(模块5): 实现完整编排逻辑。
    """
    raise NotImplementedError
    yield  # pragma: no cover
