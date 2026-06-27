"""推荐反馈事件记录服务。"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import RecommendEvent
from app.schemas.recommend import RecommendEventRequest, RecommendEventResponse


async def record_event(
    db: AsyncSession | None,
    req: RecommendEventRequest,
) -> RecommendEventResponse:
    """记录推荐反馈事件。db 不可用时仍接受事件，保证主链路不被埋点阻塞。"""
    if db is None:
        return RecommendEventResponse()

    identity_conditions = [
        RecommendEvent.event_type == req.event_type,
        RecommendEvent.request_id == req.request_id,
        RecommendEvent.session_id == req.session_id,
        RecommendEvent.user_id == req.user_id,
        RecommendEvent.product_id == req.product_id,
    ]
    if req.event_type == "exposure":
        identity_conditions.append(RecommendEvent.position == req.position)

    existing = (
        await db.execute(
            select(RecommendEvent).where(
                *identity_conditions,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        return RecommendEventResponse(event_id=f"reve_{existing.id}")

    event = RecommendEvent(
        event_type=req.event_type,
        request_id=req.request_id,
        session_id=req.session_id,
        user_id=req.user_id,
        product_id=req.product_id,
        strategy=req.strategy,
        position=req.position,
    )
    db.add(event)
    await db.commit()
    await db.refresh(event)
    return RecommendEventResponse(event_id=f"reve_{event.id}")


async def get_event_stats(db: AsyncSession | None, hours: int = 24) -> dict:
    """按事件类型统计最近 N 小时推荐反馈。"""
    hours = max(1, hours)
    if db is None:
        return {"hours": hours, "total": 0, "by_type": {}, "ctr": 0.0, "purchase_rate": 0.0}

    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    rows = (
        await db.execute(
            select(RecommendEvent.event_type, func.count())
            .where(RecommendEvent.created_at >= since)
            .group_by(RecommendEvent.event_type)
        )
    ).all()
    by_type = {str(event_type): int(count) for event_type, count in rows}
    exposure_count = by_type.get("exposure", 0)
    click_count = by_type.get("click", 0)
    purchase_count = by_type.get("purchase", 0)
    ctr = round(click_count / exposure_count, 4) if exposure_count else 0.0
    purchase_rate = round(purchase_count / exposure_count, 4) if exposure_count else 0.0
    return {
        "hours": hours,
        "total": sum(by_type.values()),
        "by_type": by_type,
        "ctr": ctr,
        "purchase_rate": purchase_rate,
    }
