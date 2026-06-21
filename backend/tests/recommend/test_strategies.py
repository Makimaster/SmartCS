import pytest

from app.schemas.recommend import ChatMessage, PersonalizedRequest
from app.services.recommend.strategies import recommend


@pytest.mark.asyncio
async def test_strategy_routes_clear_need_to_semantic():
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="送女朋友礼物，预算200左右，精致一点")]
    )

    result = await recommend(req=req, db=None)

    assert result.strategy == "semantic"
    assert result.products
    assert result.need_tags.gift_for == "女朋友"


@pytest.mark.asyncio
async def test_strategy_routes_hot_request_to_popular():
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="推荐几个热门商品")],
        limit=3,
    )

    result = await recommend(req=req, db=None)

    assert result.strategy == "popular"
    assert len(result.products) == 3


@pytest.mark.asyncio
async def test_strategy_routes_related_query_to_collaborative():
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="这个101有没有类似款")],
        limit=3,
    )

    result = await recommend(req=req, db=None)

    assert result.strategy == "collaborative"
    assert len(result.products) == 3
