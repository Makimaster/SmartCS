"""商品查询逻辑（模块 3.2）。

search 返回标准分页结构 {items,total,page,size}，
与 schemas/common.Page 字段对齐。
"""
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.product import Product


def _product_to_dict(p: Product) -> dict:
    return {
        "product_id": p.id,
        "name": p.name,
        "category": p.category,
        "price": float(p.price),
        "stock": p.stock,
        "sales_count": p.sales_count,
        "description": p.description,
        "image_url": p.image_url,
    }


async def search(
    db: AsyncSession,
    keyword: str = "",
    category: str = "",
    min_price: float | None = None,
    max_price: float | None = None,
    page: int = 1,
    size: int = 20,
) -> dict:
    """商品搜索（分页）。

    keyword 走 name 的 ILIKE 模糊匹配；category 精确；
    min/max_price 任一为 None 即跳过该过滤。
    """
    page = max(1, page)
    size = max(1, min(size, 100))

    stmt = select(Product)
    if keyword:
        stmt = stmt.where(Product.name.ilike(f"%{keyword}%"))
    if category:
        stmt = stmt.where(Product.category == category)
    if min_price is not None:
        stmt = stmt.where(Product.price >= min_price)
    if max_price is not None:
        stmt = stmt.where(Product.price <= max_price)

    # 先取 total，再分页
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar_one()

    stmt = stmt.order_by(Product.sales_count.desc()).offset((page - 1) * size).limit(size)
    products = (await db.execute(stmt)).scalars().all()

    return {
        "items": [_product_to_dict(p) for p in products],
        "total": total,
        "page": page,
        "size": size,
    }


async def get_detail(db: AsyncSession, product_id: int) -> dict | None:
    """商品详情。不存在时抛 NotFoundError。"""
    product = (
        await db.execute(select(Product).where(Product.id == product_id))
    ).scalar_one_or_none()
    if product is None:
        raise NotFoundError(f"商品 {product_id} 不存在")
    return _product_to_dict(product)
