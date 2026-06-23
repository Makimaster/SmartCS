"""物流追踪逻辑（模块 3.2）。

shipments.tracks 在 seed 阶段已生成轨迹节点（JSONB），这里直接返回。
没有 shipment 记录（比如订单还没发货）→ 抛 NotFoundError。
"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.shipment import Shipment


async def track(db: AsyncSession, order_id: int) -> dict | None:
    """返回快递公司、运单号、轨迹节点、预计送达。"""
    stmt = select(Shipment).where(Shipment.order_id == order_id)
    shipment = (await db.execute(stmt)).scalar_one_or_none()
    if shipment is None:
        raise NotFoundError(f"订单 {order_id} 暂无物流信息")

    return {
        "order_id": shipment.order_id,
        "carrier": shipment.carrier,
        "tracking_no": shipment.tracking_no,
        "status": shipment.status,
        "estimated_delivery": (
            shipment.estimated_delivery.isoformat() if shipment.estimated_delivery else None
        ),
        # tracks 字段在 JSONB 里已是 list[dict]，直接透传
        "tracks": shipment.tracks or [],
    }
