import pytest

from app.services.recommend.hot_recommender import top_n


@pytest.mark.asyncio
async def test_top_n_returns_products_sorted_by_hotness():
    products = await top_n(db=None, category="", limit=3)

    assert len(products) == 3
    assert products[0].score >= products[1].score >= products[2].score
    assert products[0].reason


@pytest.mark.asyncio
async def test_top_n_filters_category():
    products = await top_n(db=None, category="礼品", limit=5)

    assert len(products) == 5
    assert all(product.category == "礼品" for product in products)
