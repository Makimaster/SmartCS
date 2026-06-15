"""订单查询逻辑（模块 3.2）。"""
from sqlalchemy.ext.asyncio import AsyncSession


async def query_by_phone(db: AsyncSession, phone: str, limit: int = 10) -> list[dict]:
    """按手机号查询最近订单。TODO(模块3)。"""
    raise NotImplementedError


async def get_detail(db: AsyncSession, order_id: int) -> dict | None:
    """单订单详情（含商品明细）。TODO(模块3)。"""
    raise NotImplementedError
