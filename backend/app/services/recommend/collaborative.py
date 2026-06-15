"""L3 协同过滤（模块 4.2）。

MVP：基于 order_items 共现矩阵用 SQL 计算商品关联度，无需矩阵分解。
"""
from sqlalchemy.ext.asyncio import AsyncSession


async def related(db: AsyncSession, product_id: int, limit: int = 5) -> list[dict]:
    """"买了X的人也买了Y"。TODO(模块4)。"""
    raise NotImplementedError
