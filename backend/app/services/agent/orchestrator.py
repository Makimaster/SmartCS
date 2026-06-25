"""Agent 编排器（模块 5.1，集成核心）。

基于 ReAct（Reasoning + Acting）：LLM 推理 → 选工具 → 执行 → 观察 → 再推理，
直到产出最终回复。通过异步生成器把过程以 SSE 事件流式吐给 api/chat.py。

事件类型：thinking / tool_call / token / recommend / escalate / done
无 LLM_API_KEY 时进入降级模式，仍可返回提示，保证服务不崩。
"""
import json
import logging
import re
from collections.abc import AsyncGenerator
from pathlib import Path

from app.config import settings
from app.services.agent import tool_executor, tool_registry
from app.services.dialog import session_manager
from app.services.llm.client import llm_client

logger = logging.getLogger("smartcs")

_SYSTEM_PROMPT = (Path(__file__).parent / "prompts" / "system_prompt.md").read_text(
    encoding="utf-8"
)


def _done(session_id: str) -> dict:
    return {"event": "done", "data": json.dumps({"session_id": session_id})}


def _clean_response(text: str) -> str:
    """清理 LLM 回复中的工具调用细节。"""
    text = re.sub(r'[（(]\s*(调用|calling|using)\s*\w+\s*[）)]\s*', '', text)
    return text.strip()


async def run(
    session_id: str,
    message: str,
    user_id: str | None = None,
    db=None,
) -> AsyncGenerator[dict, None]:
    """Agent 主循环，yield SSE 事件。

    自动管理会话历史（从 Redis 加载、追加、保存），
    支持多轮对话记忆。
    """
    # ── 降级：未配置 LLM ──
    if not llm_client.is_configured():
        msg = "（演示模式：后端未配置 LLM_API_KEY，无法调用大模型。请在 backend/.env 配置后重试。）"
        for ch in msg:
            yield {"event": "token", "data": ch}
        yield _done(session_id)
        return

    # ── 加载历史 + 构造消息（含用户身份）───
    history = await session_manager.get_history(session_id)
    system_content = _SYSTEM_PROMPT
    if user_id:
        system_content += f"\n\n【当前用户手机号：{user_id}，已通过登录验证。查询订单/物流时直接使用该手机号，不要再反问。】"
    messages: list[dict] = [{"role": "system", "content": system_content}]
    messages.extend(history)
    messages.append({"role": "user", "content": message})

    # 记录用户消息到会话
    await session_manager.append_turn(session_id, "user", message)

    tools = tool_registry.get_tool_specs()
    ctx = {"db": db, "session_id": session_id, "user_id": user_id, "history": history}
    pending_recommend_events: list[dict] = []

    for _loop in range(tool_executor.MAX_TOOL_LOOPS):
        try:
            assistant_msg = await llm_client.chat_with_tools(messages, tools)
        except Exception as e:  # noqa: BLE001
            logger.exception("LLM 调用失败: %s", e)
            err_text = "系统繁忙，请稍后再试。"
            await session_manager.append_turn(session_id, "assistant", err_text)
            for ch in err_text:
                yield {"event": "token", "data": ch}
            yield _done(session_id)
            return

        tool_calls = getattr(assistant_msg, "tool_calls", None)

        # ── 没有工具调用 → 最终回复 ──
        if not tool_calls:
            content = _clean_response(assistant_msg.content or "")
            if content:
                await session_manager.append_turn(session_id, "assistant", content)
            for ch in content:
                yield {"event": "token", "data": ch}
            for event in pending_recommend_events:
                yield event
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
                pending_recommend_events.append(
                    {"event": "recommend", "data": json.dumps(result, ensure_ascii=False)}
                )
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
    await session_manager.append_turn(session_id, "assistant", tip)
    for ch in tip:
        yield {"event": "token", "data": ch}
    yield {"event": "escalate", "data": json.dumps({"reason": "超过最大推理轮数"}, ensure_ascii=False)}
    yield _done(session_id)
