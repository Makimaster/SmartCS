import pytest

from app.services.recommend.collaborative import related


@pytest.mark.asyncio
async def test_related_returns_same_category_or_tag_overlap_products():
    products = await related(db=None, product_id=101, limit=3)

    assert len(products) == 3
    assert all(product.product_id != 101 for product in products)
    assert products[0].score >= products[1].score
    assert products[0].reason


@pytest.mark.asyncio
async def test_related_unknown_product_returns_empty_list():
    products = await related(db=None, product_id=999999, limit=3)

    assert products == []
