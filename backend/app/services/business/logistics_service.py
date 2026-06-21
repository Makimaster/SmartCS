"""物流追踪逻辑（模块 3.2）。"""
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Shipment


def _fmt_dt(value) -> str | None:
    if value is None:
        return None
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


# 按物流状态生成可读的轨迹节点（演示用；真实接入快递 API 后替换）
_STATUS_TRACKS: dict[str, list[str]] = {
    "已发货": ["商家已发货", "已揽件", "运输中"],
    "已完成": ["商家已发货", "已揽件", "运输中", "派送中", "已签收"],
}


async def track(db: AsyncSession, order_id: int) -> dict | None:
    """返回快递公司、运单号、轨迹节点、预计送达。无物流记录返回 None。"""
    shipment = (
        await db.execute(
            select(Shipment)
            .where(Shipment.order_id == order_id)
            .order_by(desc(Shipment.updated_at))
            .limit(1)
        )
    ).scalar_one_or_none()
    if shipment is None:
        return None

    nodes = _STATUS_TRACKS.get(shipment.status, [shipment.status or "处理中"])
    tracks = [{"status": node, "desc": node} for node in nodes]

    return {
        "order_id": order_id,
        "carrier": shipment.carrier,
        "tracking_no": shipment.tracking_no,
        "status": shipment.status,
        "estimated_delivery": _fmt_dt(shipment.estimated_delivery),
        "tracks": tracks,
    }
