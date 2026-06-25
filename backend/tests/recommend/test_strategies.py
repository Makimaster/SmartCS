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
async def test_strategy_routes_broad_hot_request_to_diverse_popular(monkeypatch):
    calls = []

    async def fake_top_n(db=None, category="", limit=5):
        calls.append((category, limit))
        return []

    monkeypatch.setattr("app.services.recommend.strategies.hot_recommender.top_n", fake_top_n)
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="推荐几个热门商品")],
        limit=5,
    )

    await recommend(req=req, db=object())

    assert len(calls) > 1
    assert {category for category, _ in calls} >= {"3C数码", "服饰", "美妆", "食品", "家居"}


@pytest.mark.asyncio
async def test_strategy_routes_category_only_query_to_semantic():
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="有没有零食")],
        limit=3,
    )

    result = await recommend(req=req, db=None)

    assert result.strategy == "semantic"
    assert result.need_tags.category_intent == "食品零食"
    assert result.products
    assert {product.category for product in result.products} == {"食品零食"}


@pytest.mark.asyncio
async def test_strategy_routes_related_query_to_collaborative():
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="这个101有没有类似款")],
        limit=3,
    )

    result = await recommend(req=req, db=None)

    assert result.strategy == "collaborative"
    assert len(result.products) == 3
