"""转人工与工单生成（模块 2.3）。

触发策略：
- 连续 2 轮情感分 ≤ 2 -> 自动转人工
- 用户明确说"转人工"/"人工客服" -> 立即转接
- Agent 3 轮无解 -> 转人工
工单内容：用户信息 + 对话摘要 + 情感分 + 紧急程度。
"""


def should_escalate(sentiment_history: list[int], message: str, fail_count: int) -> bool:
    """判断是否需要转人工。TODO(模块2)。"""
    raise NotImplementedError


async def create_handoff_ticket(session_id: str, reason: str) -> int:
    """生成转人工工单，返回 ticket_id。TODO(模块2，复用模块3 ticket_service)。"""
    raise NotImplementedError
