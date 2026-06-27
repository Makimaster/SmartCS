"""L1 热门推荐。"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product import Product
from app.schemas.recommend import RecommendedProduct


async def top_n(
    db: AsyncSession | None,
    category: str = "",
    limit: int = 10,
) -> list[RecommendedProduct]:
    """按真实商品表热度返回商品。"""
    if db is None:
        return []

    if db is not None:
        statement = select(Product)
        if category:
            statement = statement.where(Product.category == category)
        statement = statement.where(Product.stock > 0)
        statement = statement.order_by(Product.sales_count.desc()).limit(limit)
        try:
            result = await db.execute(statement)
            real_products = result.scalars().all()
            if real_products:
                real_products = [
                    product for product in real_products
                    if product.stock > 0
                ]
                real_products = sorted(
                    real_products,
                    key=lambda product: product.sales_count,
                    reverse=True,
                )[:limit]
                return [
                    RecommendedProduct(
                        product_id=product.id,
                        name=product.name,
                        category=product.category,
                        price=float(product.price),
                        description=product.description or "",
                        tags=[],
                        image_url=product.image_url,
                        stock=product.stock,
                        score=float(product.sales_count),
                        reason=f"真实销量 {product.sales_count}，按商品表 sales_count 排序。",
                    )
                    for product in real_products
                ]
        except Exception:
            return []

    return []
