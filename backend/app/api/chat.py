"""对话接口（模块 5）：SSE 流式对话，驱动 Agent 编排引擎。

事件类型见数据契约 / orchestrator：
    thinking / tool_call / token / recommend / escalate / done
"""
from fastapi import APIRouter
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from app.db.session import AsyncSessionLocal
from app.services.agent import orchestrator

router = APIRouter()


class ChatRequest(BaseModel):
    session_id: str
    message: str
    user_id: str | None = None


@router.post(
    "/stream",
    name="流式对话",
    summary="流式对话",
    description="通过 POST 请求启动 Agent 编排流程，并以 SSE 事件流返回思考、工具调用、文本和完成事件。",
)
async def chat_stream(req: ChatRequest):
    """SSE 流式对话接口（POST，供 fetch+ReadableStream 使用）。"""

    async def event_generator():
        async with AsyncSessionLocal() as db:
            async for event in orchestrator.run(
                req.session_id, req.message, user_id=req.user_id, db=db
            ):
                yield event

    return EventSourceResponse(event_generator())


@router.get(
    "/stream",
    name="浏览器流式对话",
    summary="浏览器流式对话",
    description="通过 GET 请求启动 Agent 编排流程，供浏览器原生 EventSource 接收 SSE 事件流。",
)
async def chat_stream_get(session_id: str, message: str, user_id: str | None = None):
    """SSE 流式对话接口（GET，供浏览器原生 EventSource 使用）。"""

    async def event_generator():
        async with AsyncSessionLocal() as db:
            async for event in orchestrator.run(
                session_id, message, user_id=user_id, db=db
            ):
                yield event

    return EventSourceResponse(event_generator())
