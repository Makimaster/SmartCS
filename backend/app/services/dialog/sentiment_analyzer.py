"""情感识别（模块 2.3）。

LLM 对用户消息打分 1-5（1=极度不满，5=非常满意）。
关键词检测：投诉、退款、差评、欺骗、客服、态度。
"""


async def analyze(message: str) -> int:
    """返回情感分 1-5。TODO(模块2)。"""
    raise NotImplementedError
