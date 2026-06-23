"""L3 关联推荐。"""
from sqlalchemy.ext.asyncio import AsyncSession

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
