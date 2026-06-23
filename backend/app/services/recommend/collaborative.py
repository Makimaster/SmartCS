"""L3 关联推荐。"""
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.order import OrderItem
from app.models.product import Product
from app.schemas.recommend import RecommendedProduct
from app.services.recommend.mock_catalog import find_product, list_products

MOCK_COPURCHASES: dict[int, list[int]] = {
    101: [103, 503, 603, 102],
    102: [101, 103, 502, 603],
    201: [203, 202, 204],
    301: [302, 303, 701],
    401: [402, 403],
}


def _related_score(base: RecommendedProduct, candidate: RecommendedProduct) -> float:
    score = 0.0
    if candidate.category == base.category:
        score += 3
    score += len(set(base.tags) & set(candidate.tags)) * 1.5
    if candidate.product_id in MOCK_COPURCHASES.get(base.product_id, []):
        score += 4
    return round(score, 4)


async def related(
    db: AsyncSession | None,
    product_id: int,
    limit: int = 5,
) -> list[RecommendedProduct]:
    """返回与目标商品相关的商品。"""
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

    base = find_product(product_id)
    if base is None:
        return []

    candidates = [product for product in list_products() if product.product_id != product_id]
    scored = []
    for candidate in candidates:
        score = _related_score(base, candidate)
        if score <= 0:
            continue
        reason = "与当前商品类目或标签相近"
        if candidate.product_id in MOCK_COPURCHASES.get(product_id, []):
            reason = "Mock 共购关系较强，适合作为搭配或相似推荐"
        scored.append(candidate.model_copy(update={"score": score, "reason": reason}))

    scored.sort(key=lambda item: item.score, reverse=True)
    return scored[:limit]
