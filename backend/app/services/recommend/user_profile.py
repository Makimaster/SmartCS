"""基于推荐反馈事件的轻量用户画像。"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Product, RecommendEvent


def _empty_profile(user_id: str | None) -> dict:
    return {
        "user_id": user_id,
        "preferred_categories": [],
        "recent_product_ids": [],
        "price_min": None,
        "price_max": None,
    }


async def get_user_profile(
    db: AsyncSession | None,
    user_id: str | None,
    limit: int = 20,
) -> dict:
    """从用户推荐反馈中提取最小画像。"""
    if db is None or not user_id:
        return _empty_profile(user_id)

    rows = (
        await db.execute(
            select(Product.id, Product.category, Product.price)
            .join(RecommendEvent, RecommendEvent.product_id == Product.id)
            .where(
                RecommendEvent.user_id == user_id,
                RecommendEvent.event_type.in_(["click", "add_to_cart", "purchase"]),
            )
            .order_by(RecommendEvent.created_at.desc())
            .limit(limit)
        )
    ).all()
    if not rows:
        return _empty_profile(user_id)

    category_counts = {}
    category_order = {}
    recent_product_ids = []
    prices = []
    seen_product_ids = set()
    for index, (product_id, category, price) in enumerate(rows):
        category_counts[category] = category_counts.get(category, 0) + 1
        category_order.setdefault(category, index)
        product_id = int(product_id)
        if product_id not in seen_product_ids:
            seen_product_ids.add(product_id)
            recent_product_ids.append(product_id)
        prices.append(float(price))
    categories = sorted(
        category_counts,
        key=lambda category: (-category_counts[category], category_order[category]),
    )

    return {
        "user_id": user_id,
        "preferred_categories": categories,
        "recent_product_ids": recent_product_ids,
        "price_min": min(prices) if prices else None,
        "price_max": max(prices) if prices else None,
    }
