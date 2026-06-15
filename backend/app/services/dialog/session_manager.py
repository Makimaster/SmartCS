"""会话管理（模块 2.2）。

Redis 键: session:{session_id} -> {history, current_state, slots, context}
- 30 分钟无活动自动清理（TTL）
- 上下文窗口保留最近 10 轮
"""
from app.config import settings


async def get_session(session_id: str) -> dict:
    """读取会话状态，不存在则返回初始结构。TODO(模块2)。"""
    raise NotImplementedError


async def save_session(session_id: str, state: dict) -> None:
    """写回会话并刷新 TTL=settings.SESSION_TTL_SECONDS。TODO(模块2)。"""
    raise NotImplementedError


async def append_turn(session_id: str, role: str, content: str) -> None:
    """追加一轮对话，裁剪到最近 settings.MAX_DIALOG_TURNS 轮。TODO(模块2)。"""
    raise NotImplementedError
