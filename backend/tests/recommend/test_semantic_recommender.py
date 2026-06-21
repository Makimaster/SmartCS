import pytest

from app.schemas.recommend import ChatMessage
from app.services.recommend.llm_recommender import recommend


@pytest.mark.asyncio
async def test_semantic_recommendation_returns_gift_products_with_reasons():
    result = await recommend(
        [ChatMessage(role="user", content="有没有适合送女朋友的礼物，预算200左右，精致一点")],
        limit=3,
    )

    assert result.strategy == "semantic"
    assert result.need_tags.gift_for == "女朋友"
    assert len(result.products) == 3
    assert all(product.reason for product in result.products)
    assert result.products[0].score > 0


@pytest.mark.asyncio
async def test_semantic_recommendation_respects_budget():
    result = await recommend(
        [ChatMessage(role="user", content="推荐一些学生党宿舍好物，最好100以内")],
        limit=5,
    )

    assert result.products
    assert all(product.price <= 100 for product in result.products)
