"""意图路由 + 槽位填充（模块 2.1）。"""
from dataclasses import dataclass, field

from app.services.dialog.intents import Intent


@dataclass
class IntentResult:
    intent: Intent
    confidence: float
    slots: dict = field(default_factory=dict)  # 订单号 / 手机号 / 商品名 / 金额区间


async def classify(message: str, history: list[dict] | None = None) -> IntentResult:
    """LLM + Few-shot 意图分类，置信度 < 0.6 降级为 FAQ_QUERY。TODO(模块2)。"""
    raise NotImplementedError


async def fill_slots(message: str, intent: Intent) -> dict:
    """从用户话术中抽取关键槽位。TODO(模块2)。"""
    raise NotImplementedError
