"""售后工单逻辑（模块 3.2）。"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BizError, NotFoundError
from app.models import Ticket, User

# 合法的售后类型
VALID_TYPES = {"return", "exchange", "refund", "complaint"}
VALID_STATUSES = {"pending", "processing", "completed", "done"}

# 售后政策（静态配置；可后续迁到数据库由后台维护）
_POLICIES: dict[str, dict] = {
    "return": {
        "type": "return",
        "title": "退货政策",
        "content": "支持 7 天无理由退货。商品需保持完好、不影响二次销售，赠品需一并退回。"
        "非质量问题退货运费由买家承担，质量问题由商家承担。",
    },
    "exchange": {
        "type": "exchange",
        "title": "换货政策",
        "content": "签收后 7 天内可申请换货。同款不同规格可换，需商品完好。"
        "质量问题换货运费由商家承担。",
    },
    "refund": {
        "type": "refund",
        "title": "退款政策",
        "content": "未发货订单可随时申请全额退款；已签收订单需先申请退货，"
        "退货验收通过后 1-3 个工作日内原路退回。",
    },
    "complaint": {
        "type": "complaint",
        "title": "投诉处理",
        "content": "投诉将在 24 小时内由人工客服跟进处理，请保留相关凭证。",
    },
}


def _fmt_dt(value) -> str | None:
    if value is None:
        return None
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def _normalize_status(value: str | None) -> str | None:
    if value == "done":
        return "completed"
    return value


def _storage_status(value: str) -> str:
    return "done" if value == "completed" else value


async def create(
    db: AsyncSession,
    type: str,
    user_id: int | None = None,
    description: str = "",
    order_id: int | None = None,
) -> int:
    """创建售后工单，返回 ticket_id。"""
    if type not in VALID_TYPES:
        raise BizError(f"不支持的售后类型: {type}")
    if not user_id:
        raise BizError("创建售后工单需要 user_id")
    if not description:
        raise BizError("创建售后工单需要问题描述")
    ticket = Ticket(
        order_id=order_id,
        user_id=user_id,
        type=type,
        status="pending",
        description=description,
    )
    db.add(ticket)
    await db.commit()
    await db.refresh(ticket)
    return ticket.id


async def get_progress(db: AsyncSession, ticket_id: int) -> dict | None:
    """查询工单进度。工单不存在返回 None。"""
    ticket = (
        await db.execute(select(Ticket).where(Ticket.id == ticket_id))
    ).scalar_one_or_none()
    if ticket is None:
        return None
    return {
        "ticket_id": ticket.id,
        "order_id": ticket.order_id,
        "user_id": ticket.user_id,
        "type": ticket.type,
        "status": _normalize_status(ticket.status),
        "description": ticket.description,
        "created_at": _fmt_dt(ticket.created_at),
    }


async def update_status(db: AsyncSession, ticket_id: int, status: str) -> dict | None:
    """更新工单状态。工单不存在返回 None。"""
    ticket = (
        await db.execute(select(Ticket).where(Ticket.id == ticket_id))
    ).scalar_one_or_none()
    if ticket is None:
        return None
    ticket.status = _storage_status(status if status in VALID_STATUSES else "processing")
    await db.commit()
    await db.refresh(ticket)
    return await get_progress(db, ticket_id)


async def get_policy(policy_type: str) -> dict:
    """查询售后政策（退货条件、运费承担等）。"""
    policy = _POLICIES.get(policy_type)
    if policy is None:
        raise NotFoundError(f"售后政策 {policy_type} 不存在")
    return policy


async def list_tickets(
    db: AsyncSession,
    status: str | None = None,
    page: int = 1,
    size: int = 20,
) -> dict:
    """分页查询工单列表，支持按状态筛选。返回 {items, total, page, size}。"""
    from sqlalchemy import func, select

    conditions = []
    if status and status != "all":
        if status == "completed":
            conditions.append(Ticket.status.in_(["completed", "done"]))
        else:
            conditions.append(Ticket.status == status)

    total = (
        await db.execute(
            select(func.count()).select_from(Ticket).where(*conditions)
        )
    ).scalar_one()

    rows = (
        (
            await db.execute(
                select(Ticket)
                .where(*conditions)
                .order_by(Ticket.created_at.desc())
                .offset((max(1, page) - 1) * size)
                .limit(size)
            )
        )
        .scalars()
        .all()
    )

    items = []
    for t in rows:
        user_name = None
        user_phone = None
        if t.user_id:
            user = (
                await db.execute(select(User).where(User.id == t.user_id))
            ).scalar_one_or_none()
            if user:
                user_name = user.name
                user_phone = user.phone
        item = {
            "id": t.id,
            "order_id": t.order_id,
            "user_id": t.user_id,
            "user_name": user_name or f"用户{t.user_id}",
            "user_phone": user_phone or "",
            "type": t.type,
            "status": _normalize_status(t.status),
            "description": t.description,
            "sentiment": t.sentiment_score or 3,
            "summary": t.description or "",
            "created_at": _fmt_dt(t.created_at),
            "updated_at": _fmt_dt(t.updated_at),
        }
        items.append(item)

    return {"items": items, "total": total, "page": page, "size": size}
