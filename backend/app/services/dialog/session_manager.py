"""会话管理（模块 2.2）。

Redis 存储结构（JSON）：
  session:{session_id} → {
      "session_id": str,
      "current_state": "IDLE",
      "slots": {"order_id": null, "phone": null, ...},
      "history": [{"role": "user"|"assistant", "content": str, "timestamp": str}],
      "context": {
          "intent": null,
          "sentiment_history": [],
          "fail_count": 0,
          "slot_fill_count": 0,
          "user_phone": null,
          "user_name": null
      }
  }

策略：
- TTL: 30 分钟无活动自动清理
- 上下文窗口：保留最近 10 轮对话
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from app.config import settings
from app.db.redis_client import redis_client

# Redis 键前缀
_SESSION_PREFIX = "session:"


def _key(session_id: str) -> str:
    return f"{_SESSION_PREFIX}{session_id}"


def _default_session(session_id: str) -> dict:
    """返回新会话的初始结构。"""
    return {
        "session_id": session_id,
        "current_state": "IDLE",
        "slots": {
            "order_id": None,
            "phone": None,
            "product_name": None,
            "price_min": None,
            "price_max": None,
            "category": None,
            "reason": None,
            "tracking_no": None,
        },
        "history": [],
        "context": {
            "intent": None,
            "sentiment_history": [],
            "fail_count": 0,
            "slot_fill_count": 0,
            "user_phone": None,
            "user_name": None,
        },
    }


async def get_session(session_id: str) -> dict:
    """读取会话状态。不存在则返回初始结构并自动创建。"""
    raw = await redis_client.get(_key(session_id))
    if raw is None:
        session = _default_session(session_id)
        await save_session(session_id, session)
        return session
    return json.loads(raw)


async def save_session(session_id: str, state: dict) -> None:
    """写回会话并刷新 TTL。"""
    state["updated_at"] = datetime.now(timezone.utc).isoformat()
    await redis_client.setex(
        _key(session_id),
        settings.SESSION_TTL_SECONDS,
        json.dumps(state, ensure_ascii=False),
    )


async def append_turn(session_id: str, role: str, content: str) -> None:
    """追加一轮对话，自动裁剪到最近 MAX_DIALOG_TURNS 轮。

    Args:
        session_id: 会话 ID
        role: user / assistant
        content: 消息文本
    """
    session = await get_session(session_id)
    session["history"].append({
        "role": role,
        "content": content,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    # 裁剪：保留最近 N 轮（每轮 = user + assistant 各 1 条）
    max_messages = settings.MAX_DIALOG_TURNS * 2
    if len(session["history"]) > max_messages:
        session["history"] = session["history"][-max_messages:]

    # 更新上下文中的用户手机号（自动记忆）
    if role == "user":
        slots = session.get("slots", {})
        phone = slots.get("phone")
        if phone:
            session["context"]["user_phone"] = phone

    await save_session(session_id, session)


async def get_history(session_id: str) -> list[dict]:
    """获取纯对话历史（不含元数据），供 LLM 调用。"""
    session = await get_session(session_id)
    return [
        {"role": h["role"], "content": h["content"]}
        for h in session["history"]
    ]


async def update_slots(session_id: str, new_slots: dict) -> None:
    """合并更新槽位（不会清空已有值）。"""
    session = await get_session(session_id)
    for k, v in new_slots.items():
        if v is not None:
            session["slots"][k] = v
    await save_session(session_id, session)


async def update_state(session_id: str, state: str) -> None:
    """更新对话状态。"""
    session = await get_session(session_id)
    session["current_state"] = state
    await save_session(session_id, session)


async def update_context(session_id: str, **kwargs) -> None:
    """更新上下文字段（如 intent / fail_count / sentiment_history）。"""
    session = await get_session(session_id)
    ctx = session["context"]
    for k, v in kwargs.items():
        ctx[k] = v
    await save_session(session_id, session)


async def delete_session(session_id: str) -> None:
    """删除会话（会话结束或过期）。"""
    await redis_client.delete(_key(session_id))
