"""售后工单逻辑（模块 3.2）。

- create / get_progress 与 PostgreSQL 交互
- get_policy 是静态政策文案，供 Agent / 前端直接展示
"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BizError, NotFoundError
from app.models.ticket import Ticket

# 工单类型与售后政策字典；模块 5 Agent 可直接把 content 念给用户。
TICKET_TYPES = {"return", "exchange", "refund", "complaint"}

POLICIES: dict[str, dict] = {
    "return": {
        "title": "退货政策",
        "content": "签收后 7 天内可申请无理由退货，商品需保持完好。"
        "符合无理由退货条件的运费由买家承担；商品存在质量问题时由商家承担。",
        "duration_days": 7,
        "freight_bearer": "buyer",
    },
    "exchange": {
        "title": "换货政策",
        "content": "签收后 15 天内可申请换货（同款不同规格/颜色）。"
        "质量问题运费由商家承担，其他情况由买家承担。",
        "duration_days": 15,
        "freight_bearer": "buyer",
    },
    "refund": {
        "title": "退款政策",
        "content": "未发货订单可直接全额退款；已发货订单需先发起退货流程，"
        "商家收到退货后 3 个工作日内原路退款。",
        "duration_days": 3,
        "freight_bearer": "n/a",
    },
    "complaint": {
        "title": "投诉处理",
        "content": "投诉受理后 24 小时内由专属客服跟进，48 小时内给出处理方案。",
        "duration_days": 2,
        "freight_bearer": "n/a",
    },
}


async def create(db: AsyncSession, **fields) -> int:
    """创建工单，返回 ticket_id。

    必填：user_id、type；可选：order_id、description、sentiment_score。
    """
    ticket_type = fields.get("type")
    if ticket_type not in TICKET_TYPES:
        raise BizError(f"非法工单类型: {ticket_type}")
    if "user_id" not in fields:
        raise BizError("缺少必填字段 user_id")

    ticket = Ticket(
        order_id=fields.get("order_id"),
        user_id=fields["user_id"],
        type=ticket_type,
        status=fields.get("status", "pending"),
        description=fields.get("description"),
        sentiment_score=fields.get("sentiment_score"),
    )
    db.add(ticket)
    await db.commit()
    await db.refresh(ticket)
    return ticket.id


async def get_progress(db: AsyncSession, ticket_id: int) -> dict | None:
    """查询工单进度。不存在时抛 NotFoundError。"""
    stmt = select(Ticket).where(Ticket.id == ticket_id)
    ticket = (await db.execute(stmt)).scalar_one_or_none()
    if ticket is None:
        raise NotFoundError(f"工单 {ticket_id} 不存在")

    return {
        "ticket_id": ticket.id,
        "order_id": ticket.order_id,
        "user_id": ticket.user_id,
        "type": ticket.type,
        "status": ticket.status,
        "description": ticket.description,
        "sentiment_score": ticket.sentiment_score,
        "created_at": ticket.created_at.isoformat() if ticket.created_at else None,
        "updated_at": ticket.updated_at.isoformat() if ticket.updated_at else None,
    }


async def get_policy(policy_type: str) -> dict:
    """查询售后政策（退货条件、运费承担等）。

    无 DB 依赖，故 async 仅为保持接口风格统一。
    """
    if policy_type not in POLICIES:
        raise NotFoundError(f"未知售后类型: {policy_type}")
    return {"type": policy_type, **POLICIES[policy_type]}
