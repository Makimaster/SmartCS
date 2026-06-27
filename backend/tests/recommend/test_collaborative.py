import pytest

from app.services.recommend.collaborative import related


@pytest.mark.asyncio
async def test_related_returns_empty_without_real_product_source():
    products = await related(db=None, product_id=101, limit=3)

    assert products == []


@pytest.mark.asyncio
async def test_related_unknown_product_returns_empty_list():
    products = await related(db=None, product_id=999999, limit=3)

    assert products == []
