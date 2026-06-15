"""转人工与工单生成（模块 2.3）。

转人工触发条件（满足任一即触发）：
1. 连续 2 轮情感分 ≤ 2 → 自动转人工
2. 用户明确说"转人工"/"人工客服" → 立即转接
3. Agent 连续 3 轮无法处理 → 转人工

工单内容：用户信息 + 对话摘要 + 情感分 + 紧急程度。
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ticket import Ticket
from app.services.llm.client import llm_client

PROMPTS_DIR = Path(__file__).parent / "prompts"


# ── 转人工判断 ────────────────────────────────────────────

def should_escalate(
    sentiment_history: list[int],
    message: str,
    fail_count: int,
    max_sentiment_low: int = 2,
    max_fail: int = 3,
) -> tuple[bool, str]:
    """判断是否需要转人工。

    Args:
        sentiment_history: 最近 N 轮情感分列表（最新在末尾）
        message: 用户最新消息
        fail_count: Agent 连续无法处理的轮次计数
        max_sentiment_low: 连续低情感分的最大容忍轮次（默认 2）
        max_fail: 最大失败轮次（默认 3）
    Returns:
        (是否需要转人工, 转人工原因)
    """
    # 条件1：连续 N 轮情感分 ≤ 2
    if len(sentiment_history) >= max_sentiment_low:
        recent = sentiment_history[-max_sentiment_low:]
        if all(s <= 2 for s in recent):
            return True, f"连续 {max_sentiment_low} 轮情感分偏低（{recent}）"

    # 条件2：用户明确要求转人工
    explicit = {"转人工", "人工客服", "找真人", "找人工", "叫你们领导", "投诉客服"}
    if any(phrase in message for phrase in explicit):
        return True, "用户明确要求转人工"

    # 条件3：Agent 多轮无解
    if fail_count >= max_fail:
        return True, f"Agent 连续 {fail_count} 轮无法处理，已达上限"

    return False, ""


def is_explicit_escalate(message: str) -> bool:
    """判断用户消息是否明确表达了转人工诉求。"""
    explicit = {"转人工", "人工客服", "找真人", "找人工", "叫你们领导", "我要投诉"}
    return any(phrase in message for phrase in explicit)


# ── 紧急程度判定 ────────────────────────────────────────────

def urgency_level(sentiment: int, message: str) -> str:
    """根据情感分和消息内容判定紧急程度。

    Returns:
        high / medium / low
    """
    if sentiment <= 1:
        return "high"
    if sentiment <= 2 or is_explicit_escalate(message):
        return "high"
    return "medium"


# ── 工单生成 ──────────────────────────────────────────────

async def create_handoff_ticket(
    db: AsyncSession,
    user_id: int | None,
    session_id: str,
    reason: str,
    history: list[dict],
    sentiment_score: int,
) -> Ticket:
    """生成转人工工单并持久化。

    Args:
        db: 数据库会话
        user_id: 用户 ID（可能为 None）
        session_id: 会话 ID
        reason: 转人工原因
        history: 对话历史
        sentiment_score: 最新情感分
    Returns:
        创建好的 Ticket 实例
    """
    # 生成对话摘要
    summary_data = await _generate_summary(history)

    ticket = Ticket(
        user_id=user_id or 0,  # 匿名用户使用 0
        type="complaint" if sentiment_score <= 2 else "refund",
        status="pending",
        description=json.dumps(
            {
                "session_id": session_id,
                "reason": reason,
                "sentiment_score": sentiment_score,
                "urgency": urgency_level(sentiment_score, reason),
                "summary": summary_data,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
            ensure_ascii=False,
        ),
        sentiment_score=sentiment_score,
    )

    db.add(ticket)
    await db.commit()
    await db.refresh(ticket)

    return ticket


# ── 对话摘要（模块 2.2，公开函数供会话正常结束使用）─────────

async def generate_summary(history: list[dict]) -> dict:
    """调用 LLM 生成对话摘要。

    用途：
    - 会话结束时自动生成，存入 PostgreSQL（模块 5 编排引擎调用）
    - 转人工工单中嵌入摘要（create_handoff_ticket 内部调用）

    Args:
        history: 对话历史列表 [{"role": "user"|"assistant", "content": "..."}]
    Returns:
        {"user_question": str, "resolution": str, "satisfaction_estimate": "高/中/低",
         "intent_chain": [...], "key_info": {...}}
    """
    try:
        prompt = (PROMPTS_DIR / "summary.md").read_text(encoding="utf-8")
        history_text = json.dumps(history, ensure_ascii=False, indent=2)
        messages = [
            {"role": "system", "content": prompt},
            {"role": "user", "content": f"对话历史：\n{history_text}"},
        ]
        response = await llm_client.chat(
            messages,
            temperature=0.3,
            response_format={"type": "json_object"},
        )

        import re as _re
        text = response.strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            m = _re.search(r"\{[\s\S]*\}", text)
            return json.loads(m.group(0)) if m else {}

    except Exception:
        return {
            "user_question": "对话摘要生成失败",
            "resolution": "未知",
            "satisfaction_estimate": "中",
        }


# 私有引用：供 create_handoff_ticket 内部使用，不对外暴露
_generate_summary = generate_summary
