import pytest

from app.schemas.recommend import ChatMessage
from app.services.recommend.llm_recommender import recommend


@pytest.mark.asyncio
async def test_semantic_recommendation_returns_empty_without_real_product_source():
    result = await recommend(
        [ChatMessage(role="user", content="有没有适合送女朋友的礼物，预算200左右，精致一点")],
        limit=3,
    )

    assert result.strategy == "semantic"
    assert result.need_tags.gift_for == "女朋友"
    assert result.products == []
    assert result.debug_info.route_reason == "用户需求可结构化，但缺少真实商品源"


@pytest.mark.asyncio
async def test_semantic_recommendation_extracts_budget_without_real_product_source():
    result = await recommend(
        [ChatMessage(role="user", content="推荐一些学生党宿舍好物，最好100以内")],
        limit=5,
    )

    assert result.products == []
    assert result.need_tags.budget_max == 100
