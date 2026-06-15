"""推荐策略调度（模块 4.1）。

三层策略：
- L1 冷启动：热门推荐（新用户/无上下文）
- L2 语义匹配：LLM-Based（用户描述需求）
- L3 协同过滤：关联推荐（已有浏览/购买）
"""


async def recommend(conversation_history: list[dict], user_id: str | None = None) -> dict:
    """根据上下文选择合适策略并返回推荐结果。TODO(模块4)。

    返回: {"products": [...], "reason": "...", "strategy": "semantic|popular|collaborative"}
    """
    raise NotImplementedError
