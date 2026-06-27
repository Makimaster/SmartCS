"""L3 关联推荐。"""
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.order import OrderItem
from app.models.product import Product
from app.schemas.recommend import RecommendedProduct


async def related(
    db: AsyncSession | None,
    product_id: int,
    limit: int = 5,
) -> list[RecommendedProduct]:
    """返回与目标商品相关的商品。"""
    if db is None:
        return []

    if db is not None:
        target_orders = select(OrderItem.order_id).where(OrderItem.product_id == product_id)
        statement = (
            select(Product, func.count(OrderItem.id).label("co_count"))
            .join(OrderItem, OrderItem.product_id == Product.id)
            .where(OrderItem.order_id.in_(target_orders))
            .where(OrderItem.product_id != product_id)
            .group_by(Product.id)
            .order_by(desc("co_count"), Product.sales_count.desc())
            .limit(limit)
        )
        try:
            result = await db.execute(statement)
            rows = result.all()
            if rows:
                return [
                    RecommendedProduct(
                        product_id=product.id,
                        name=product.name,
                        category=product.category,
                        price=float(product.price),
                        description=product.description or "",
                        tags=[],
                        image_url=product.image_url,
                        score=float(co_count),
                        reason=f"真实订单共现 {co_count} 次，常与当前商品一起购买。",
                    )
                    for product, co_count in rows
                ]
        except Exception:
            pass

    return []
