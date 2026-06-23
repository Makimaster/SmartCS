"""L1 热门推荐。"""
from sqlalchemy.ext.asyncio import AsyncSession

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
    """按热度返回商品。

    当前阶段使用 Mock 商品池。保留 db 参数，使后续可切换为 PostgreSQL 查询而不改 API。
    """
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
