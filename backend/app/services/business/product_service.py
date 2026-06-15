"""商品查询逻辑（模块 3.2）。"""
from sqlalchemy.ext.asyncio import AsyncSession


async def search(
    db: AsyncSession,
    keyword: str = "",
    category: str = "",
    min_price: float | None = None,
    max_price: float | None = None,
    page: int = 1,
    size: int = 20,
) -> dict:
    """商品搜索（分页）。TODO(模块3)。"""
    raise NotImplementedError


async def get_detail(db: AsyncSession, product_id: int) -> dict | None:
    """商品详情。TODO(模块3)。"""
    raise NotImplementedError
