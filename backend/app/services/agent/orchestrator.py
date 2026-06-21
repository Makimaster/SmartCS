"""Agent 编排器（模块 5.1，集成核心）。

基于 ReAct（Reasoning + Acting）：LLM 推理 → 选工具 → 执行 → 观察 → 再推理，
直到产出最终回复。通过异步生成器把过程以 SSE 事件流式吐给 api/chat.py。

事件类型：thinking / tool_call / token / recommend / escalate / done
无 LLM_API_KEY 时进入降级模式，仍可返回提示，保证服务不崩。
"""
import json
import logging
from collections.abc import AsyncGenerator
from pathlib import Path

from app.services.agent import tool_executor, tool_registry
from app.services.llm.client import llm_client

logger = logging.getLogger("smartcs")

_SYSTEM_PROMPT = (Path(__file__).parent / "prompts" / "system_prompt.md").read_text(
    encoding="utf-8"
)


def _done(session_id: str) -> dict:
    return {"event": "done", "data": json.dumps({"session_id": session_id})}


async def run(
    session_id: str,
    message: str,
    user_id: str | None = None,
    db=None,
    history: list[dict] | None = None,
) -> AsyncGenerator[dict, None]:
    """Agent 主循环，yield SSE 事件。"""
    # ── 降级：未配置 LLM ──
    if not llm_client.is_configured():
        msg = "（演示模式：后端未配置 LLM_API_KEY，无法调用大模型。请在 backend/.env 配置后重试。）"
        for ch in msg:
            yield {"event": "token", "data": ch}
        yield _done(session_id)
        return

    messages: list[dict] = [{"role": "system", "content": _SYSTEM_PROMPT}]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": message})

    tools = tool_registry.get_tool_specs()
    ctx = {"db": db, "session_id": session_id, "user_id": user_id}

    for _loop in range(tool_executor.MAX_TOOL_LOOPS):
        yield {"event": "thinking", "data": "正在思考..."}

        try:
            assistant_msg = await llm_client.chat_with_tools(messages, tools)
        except Exception as e:  # noqa: BLE001
            logger.exception("LLM 调用失败: %s", e)
            yield {"event": "token", "data": "系统繁忙，请稍后再试。"}
            yield _done(session_id)
            return

        tool_calls = getattr(assistant_msg, "tool_calls", None)

        # ── 没有工具调用 → 最终回复 ──
        if not tool_calls:
            content = assistant_msg.content or ""
            for ch in content:
                yield {"event": "token", "data": ch}
            yield _done(session_id)
            return

        # ── 有工具调用 → 执行并回灌结果，继续推理 ──
        messages.append(
            {
                "role": "assistant",
                "content": assistant_msg.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in tool_calls
                ],
            }
        )

        for tc in tool_calls:
            name = tc.function.name
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}

            yield {"event": "tool_call", "data": f"正在调用「{name}」..."}
            result = await tool_executor.execute(name, args, ctx)

            # 特定工具额外推送结构化事件给前端
            if name == "recommend_products" and result.get("products"):
                yield {"event": "recommend", "data": json.dumps(result, ensure_ascii=False)}
            if name == "escalate_to_human":
                yield {"event": "escalate", "data": json.dumps(result, ensure_ascii=False)}

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )

    # ── 超过最大轮数 → 降级转人工 ──
    tip = "抱歉，这个问题有点复杂，正在为您转接人工客服。"
    for ch in tip:
        yield {"event": "token", "data": ch}
    yield {"event": "escalate", "data": json.dumps({"reason": "超过最大推理轮数"}, ensure_ascii=False)}
    yield _done(session_id)
