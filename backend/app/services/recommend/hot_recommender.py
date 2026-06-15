"""L1 热门推荐（模块 4.2）。"""
from sqlalchemy.ext.asyncio import AsyncSession


async def top_n(db: AsyncSession, category: str = "", limit: int = 10) -> list[dict]:
    """按 sales_count 倒序，支持类目过滤。TODO(模块4)。"""
    raise NotImplementedError
