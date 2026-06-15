"""物流追踪逻辑（模块 3.2）。"""
from sqlalchemy.ext.asyncio import AsyncSession


async def track(db: AsyncSession, order_id: int) -> dict | None:
    """返回快递公司、运单号、轨迹节点、预计送达。TODO(模块3)。"""
    raise NotImplementedError
