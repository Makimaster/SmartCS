"""对话接口（模块 5 负责对接 Agent 编排引擎）。

核心：SSE 流式对话。事件类型见项目规划 5.3：
    thinking / tool_call / token / recommend / escalate / done
"""
import asyncio
import json

from fastapi import APIRouter
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

router = APIRouter()


class ChatRequest(BaseModel):
    session_id: str
    message: str
    user_id: str | None = None


@router.post("/stream")
async def chat_stream(req: ChatRequest):
    """SSE 流式对话接口。

    TODO(模块5): 接入 agent.orchestrator，把推理 / 工具调用 / token
    逐步通过 SSE 推送。下面是可直接联调的占位实现。
    """

    async def event_generator():
        yield {"event": "thinking", "data": "正在理解您的问题..."}
        await asyncio.sleep(0.2)
        # 占位：逐字推送
        for ch in f"（骨架占位回复）你说的是：{req.message}":
            yield {"event": "token", "data": ch}
            await asyncio.sleep(0.02)
        yield {"event": "done", "data": json.dumps({"session_id": req.session_id})}

    return EventSourceResponse(event_generator())
