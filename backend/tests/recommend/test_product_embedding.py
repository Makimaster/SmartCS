import pytest

from app.schemas.recommend import RecommendedProduct
from app.services.recommend.product_embedding import build_product_text, rebuild_all, sync_product


def test_build_product_text_contains_searchable_fields():
    product = RecommendedProduct(
        product_id=101,
        name="香薰蜡烛礼盒",
        category="礼品",
        price=199,
        description="适合送女友的精致礼物",
        tags=["送女友", "精致"],
    )

    text = build_product_text(product)

    assert "香薰蜡烛礼盒" in text
    assert "礼品" in text
    assert "送女友" in text
    assert "精致" in text


@pytest.mark.asyncio
async def test_sync_product_returns_false_for_unknown_product():
    synced = await sync_product(999999)

    assert synced is False


@pytest.mark.asyncio
async def test_rebuild_all_returns_zero_without_real_product_source():
    count = await rebuild_all()

    assert count == 0
