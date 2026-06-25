"""L1 热门推荐。"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product import Product
from app.schemas.recommend import RecommendedProduct
from app.services.recommend.mock_catalog import MOCK_PRODUCTS, product_metric


def _hot_score(product_id: int) -> float:
    sales_count = product_metric(product_id, "sales_count")
    rating = product_metric(product_id, "rating")
    return round(sales_count / 1000 + rating, 4)


async def top_n(
    db: AsyncSession | None,
    category: str = "",
    limit: int = 10,
) -> list[RecommendedProduct]:
    """按热度返回商品，优先使用真实商品表，失败时回退 Mock 商品池。"""
    if db is not None:
        statement = select(Product)
        if category:
            statement = statement.where(Product.category == category)
        statement = statement.order_by(Product.sales_count.desc()).limit(limit)
        try:
            result = await db.execute(statement)
            real_products = result.scalars().all()
            if real_products:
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
                        score=float(product.sales_count),
                        reason=f"真实销量 {product.sales_count}，按商品表 sales_count 排序。",
                    )
                    for product in real_products
                ]
        except Exception:
            pass

    items = MOCK_PRODUCTS
    if category:
        items = [item for item in items if item["category"] == category]

    products = [
        RecommendedProduct(
            product_id=item["product_id"],
            name=item["name"],
            category=item["category"],
            price=float(item["price"]),
            description=item["description"],
            tags=list(item["tags"]),
            image_url=item.get("image_url"),
            score=_hot_score(item["product_id"]),
            reason=f"近期销量 {item['sales_count']}，评分 {item['rating']}，适合作为热门推荐。",
        )
        for item in items
    ]
    products.sort(key=lambda product: product.score, reverse=True)
    return products[:limit]
