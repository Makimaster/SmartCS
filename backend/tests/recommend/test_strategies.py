import pytest

from app.schemas.recommend import ChatMessage, PersonalizedRequest
from app.services.recommend.strategies import recommend


@pytest.mark.asyncio
async def test_strategy_routes_clear_need_to_semantic_without_mock_products():
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="送女朋友礼物，预算200左右，精致一点")]
    )

    result = await recommend(req=req, db=None)

    assert result.strategy == "semantic"
    assert result.products == []
    assert result.need_tags.gift_for == "女朋友"


@pytest.mark.asyncio
async def test_strategy_routes_hot_request_to_popular():
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="推荐几个热门商品")],
        limit=3,
    )

    result = await recommend(req=req, db=None)

    assert result.strategy == "popular"
    assert result.products == []


@pytest.mark.asyncio
async def test_strategy_explicit_hot_request_ignores_stale_semantic_slots(monkeypatch):
    calls = []

    async def fake_top_n(db=None, category="", limit=5):
        calls.append((category, limit))
        return []

    async def fake_semantic_recommend(conversation_history, limit=5, db=None, slots=None, profile=None, config=None):
        raise AssertionError("当前明确要求热门榜时不应继承旧语义槽位")

    monkeypatch.setattr("app.services.recommend.strategies.hot_recommender.top_n", fake_top_n)
    monkeypatch.setattr("app.services.recommend.strategies.llm_recommender.recommend", fake_semantic_recommend)
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="推荐零食")],
        current_query="看看热门排行榜",
        slots={"category": "食品", "product_name": "零食"},
        limit=3,
    )

    result = await recommend(req=req, db=object())

    assert result.strategy == "popular"
    assert calls


@pytest.mark.asyncio
async def test_strategy_hot_request_uses_current_query_category(monkeypatch):
    calls = []

    async def fake_top_n(db=None, category="", limit=5):
        calls.append((category, limit))
        return []

    monkeypatch.setattr("app.services.recommend.strategies.hot_recommender.top_n", fake_top_n)
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="刚才推荐耳机")],
        current_query="看看热门零食排行榜",
        slots={"category": "3C数码", "product_name": "耳机"},
        limit=3,
    )

    result = await recommend(req=req, db=object())

    assert result.strategy == "popular"
    assert calls == [("食品", 3)]


@pytest.mark.asyncio
async def test_strategy_hot_request_uses_current_query_budget(monkeypatch):
    from app.schemas.recommend import RecommendedProduct

    async def fake_top_n(db=None, category="", limit=5):
        return [
            RecommendedProduct(
                product_id=1,
                name="预算内热门零食",
                category="食品",
                price=99,
                description="符合当前预算",
            ),
            RecommendedProduct(
                product_id=2,
                name="超预算热门零食",
                category="食品",
                price=699,
                description="超过当前预算",
            ),
        ]

    monkeypatch.setattr("app.services.recommend.strategies.hot_recommender.top_n", fake_top_n)
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="推荐热门商品")],
        current_query="看看500以内的热门零食",
        limit=5,
    )

    result = await recommend(req=req, db=object())

    assert result.strategy == "popular"
    assert [product.product_id for product in result.products] == [1]


@pytest.mark.asyncio
async def test_strategy_applies_price_filters_to_popular_results(monkeypatch):
    from app.schemas.recommend import RecommendedProduct

    async def fake_top_n(db=None, category="", limit=5):
        return [
            RecommendedProduct(
                product_id=1,
                name="低价商品",
                category="食品",
                price=50,
                description="低于筛选价",
            ),
            RecommendedProduct(
                product_id=2,
                name="匹配商品",
                category="食品",
                price=150,
                description="匹配筛选价",
            ),
            RecommendedProduct(
                product_id=3,
                name="高价商品",
                category="食品",
                price=500,
                description="高于筛选价",
            ),
        ]

    monkeypatch.setattr("app.services.recommend.strategies.hot_recommender.top_n", fake_top_n)
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="推荐几个热门商品")],
        category="食品",
        price_min=100,
        price_max=200,
        limit=5,
    )

    result = await recommend(req=req, db=None)

    assert result.strategy == "popular"
    assert [product.product_id for product in result.products] == [2]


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
async def test_strategy_uses_user_profile_categories_for_broad_hot_request(monkeypatch):
    calls = []

    async def fake_get_user_profile(db=None, user_id=None, limit=20):
        return {
            "user_id": user_id,
            "preferred_categories": ["食品", "3C数码"],
            "recent_product_ids": [],
            "price_min": None,
            "price_max": None,
        }

    async def fake_top_n(db=None, category="", limit=5):
        calls.append((category, limit))
        return []

    monkeypatch.setattr("app.services.recommend.strategies.user_profile.get_user_profile", fake_get_user_profile)
    monkeypatch.setattr("app.services.recommend.strategies.hot_recommender.top_n", fake_top_n)
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="推荐几个热门商品")],
        user_id="u_001",
        limit=5,
    )

    await recommend(req=req, db=object())

    assert calls[:2] == [("食品", 1), ("3C数码", 1)]


@pytest.mark.asyncio
async def test_strategy_passes_user_profile_to_semantic_recommender(monkeypatch):
    captured = {}

    async def fake_get_user_profile(db=None, user_id=None, limit=20):
        return {
            "user_id": user_id,
            "preferred_categories": ["食品"],
            "recent_product_ids": [],
            "price_min": 50.0,
            "price_max": 200.0,
        }

    async def fake_semantic_recommend(conversation_history, limit=5, db=None, slots=None, profile=None, config=None):
        from app.schemas.recommend import RecommendationResult

        captured["profile"] = profile
        captured["config"] = config
        return RecommendationResult(
            strategy="semantic",
            reason="ok",
            products=[],
        )

    monkeypatch.setattr("app.services.recommend.strategies.user_profile.get_user_profile", fake_get_user_profile)
    monkeypatch.setattr("app.services.recommend.strategies.llm_recommender.recommend", fake_semantic_recommend)
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="推荐一些通勤用的东西")],
        user_id="u_001",
        limit=5,
    )

    await recommend(req=req, db=object())

    assert captured["profile"]["preferred_categories"] == ["食品"]
    assert captured["config"].fallback_strategy == "popular"


@pytest.mark.asyncio
async def test_strategy_merges_top_level_filters_into_semantic_slots(monkeypatch):
    captured = {}

    async def fake_semantic_recommend(conversation_history, limit=5, db=None, slots=None, profile=None, config=None):
        from app.schemas.recommend import RecommendationResult

        captured["slots"] = slots
        return RecommendationResult(
            strategy="semantic",
            reason="ok",
            products=[],
        )

    monkeypatch.setattr("app.services.recommend.strategies.llm_recommender.recommend", fake_semantic_recommend)
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="推荐几款通勤耳机")],
        category="3C数码",
        price_min=100,
        price_max=500,
        slots={"product_name": "耳机"},
        limit=5,
    )

    await recommend(req=req, db=None)

    assert captured["slots"] == {
        "product_name": "耳机",
        "category": "3C数码",
        "price_min": 100,
        "price_max": 500,
    }


@pytest.mark.asyncio
async def test_strategy_passes_current_query_to_semantic_recommender(monkeypatch):
    captured = {}

    async def fake_semantic_recommend(conversation_history, limit=5, db=None, slots=None, profile=None, config=None):
        from app.schemas.recommend import RecommendationResult

        captured["contents"] = [message.content for message in conversation_history]
        return RecommendationResult(
            strategy="semantic",
            reason="ok",
            products=[],
        )

    monkeypatch.setattr("app.services.recommend.strategies.llm_recommender.recommend", fake_semantic_recommend)
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="刚才先看看热门")],
        current_query="现在推荐几款通勤耳机",
        limit=5,
    )

    await recommend(req=req, db=object())

    assert captured["contents"][-1] == "现在推荐几款通勤耳机"


@pytest.mark.asyncio
async def test_strategy_continues_semantic_recommendation_from_existing_slots(monkeypatch):
    captured = {}

    async def fake_semantic_recommend(conversation_history, limit=5, db=None, slots=None, profile=None, config=None):
        from app.schemas.recommend import RecommendationResult

        captured["slots"] = slots
        return RecommendationResult(
            strategy="semantic",
            reason="ok",
            products=[],
        )

    async def fake_top_n(db=None, category="", limit=5):
        raise AssertionError("续推已有品类时不应回退热门")

    monkeypatch.setattr("app.services.recommend.strategies.llm_recommender.recommend", fake_semantic_recommend)
    monkeypatch.setattr("app.services.recommend.strategies.hot_recommender.top_n", fake_top_n)
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="推荐零食")],
        current_query="再推荐几个",
        slots={"category": "食品"},
        limit=5,
    )

    result = await recommend(req=req, db=object())

    assert result.strategy == "semantic"
    assert captured["slots"]["category"] == "食品"


@pytest.mark.asyncio
async def test_strategy_clears_stale_product_slot_when_current_query_changes_need(monkeypatch):
    captured = {}

    async def fake_semantic_recommend(conversation_history, limit=5, db=None, slots=None, profile=None, config=None):
        from app.schemas.recommend import RecommendationResult

        captured["slots"] = slots
        return RecommendationResult(
            strategy="semantic",
            reason="ok",
            products=[],
        )

    monkeypatch.setattr("app.services.recommend.strategies.llm_recommender.recommend", fake_semantic_recommend)
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="推荐耳机")],
        current_query="不要耳机了，换成零食",
        slots={"product_name": "耳机", "category": "3C数码"},
        limit=5,
    )

    result = await recommend(req=req, db=object())

    assert result.strategy == "semantic"
    assert "product_name" not in captured["slots"]
    assert captured["slots"]["category"] == "食品"


@pytest.mark.asyncio
async def test_strategy_current_query_budget_overrides_stale_slot(monkeypatch):
    captured = {}

    async def fake_semantic_recommend(conversation_history, limit=5, db=None, slots=None, profile=None, config=None):
        from app.schemas.recommend import RecommendationResult

        captured["slots"] = slots
        return RecommendationResult(
            strategy="semantic",
            reason="ok",
            products=[],
        )

    monkeypatch.setattr("app.services.recommend.strategies.llm_recommender.recommend", fake_semantic_recommend)
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="推荐100以内的零食")],
        current_query="换成500以内的零食",
        slots={"category": "食品", "price_min": 50, "price_max": 100},
        limit=5,
    )

    await recommend(req=req, db=object())

    assert captured["slots"]["category"] == "食品"
    assert "price_min" not in captured["slots"]
    assert captured["slots"]["price_max"] == 500


@pytest.mark.asyncio
async def test_strategy_current_query_product_name_overrides_stale_slot(monkeypatch):
    captured = {}

    async def fake_semantic_recommend(conversation_history, limit=5, db=None, slots=None, profile=None, config=None):
        from app.schemas.recommend import RecommendationResult

        captured["slots"] = slots
        return RecommendationResult(
            strategy="semantic",
            reason="ok",
            products=[],
        )

    monkeypatch.setattr("app.services.recommend.strategies.llm_recommender.recommend", fake_semantic_recommend)
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="推荐耳机")],
        current_query="推荐手机",
        slots={"category": "3C数码", "product_name": "耳机"},
        limit=5,
    )

    await recommend(req=req, db=object())

    assert captured["slots"]["category"] == "3C数码"
    assert captured["slots"]["product_name"] == "手机"


@pytest.mark.asyncio
async def test_strategy_preserves_new_product_when_current_query_negates_old_slot(monkeypatch):
    captured = {}

    async def fake_semantic_recommend(conversation_history, limit=5, db=None, slots=None, profile=None, config=None):
        from app.schemas.recommend import RecommendationResult

        captured["slots"] = slots
        return RecommendationResult(
            strategy="semantic",
            reason="ok",
            products=[],
        )

    monkeypatch.setattr("app.services.recommend.strategies.llm_recommender.recommend", fake_semantic_recommend)
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="推荐耳机")],
        current_query="不要耳机了，推荐手机",
        slots={"category": "3C数码", "product_name": "耳机"},
        limit=5,
    )

    await recommend(req=req, db=object())

    assert captured["slots"]["category"] == "3C数码"
    assert captured["slots"]["product_name"] == "手机"


@pytest.mark.asyncio
async def test_strategy_preserves_semantic_alternatives_without_popular_fallback(monkeypatch):
    from app.schemas.recommend import RecommendedProduct, RecommendationResult

    async def fake_semantic_recommend(conversation_history, limit=5, db=None, slots=None, profile=None, config=None):
        return RecommendationResult(
            strategy="semantic",
            reason="没有完全匹配，给出替代方向。",
            products=[],
            alternatives=[
                RecommendedProduct(
                    product_id=301,
                    name="替代商品",
                    category="3C数码",
                    price=99,
                    description="替代方向",
                )
            ],
        )

    async def fake_top_n(db=None, category="", limit=5):
        raise AssertionError("语义推荐已有替代建议时不应回退热门")

    monkeypatch.setattr("app.services.recommend.strategies.llm_recommender.recommend", fake_semantic_recommend)
    monkeypatch.setattr("app.services.recommend.strategies.hot_recommender.top_n", fake_top_n)

    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="推荐手机")],
        slots={"product_name": "手机", "category": "3C数码"},
        limit=5,
    )

    result = await recommend(req=req, db=object())

    assert result.strategy == "semantic"
    assert result.products == []
    assert [product.product_id for product in result.alternatives] == [301]


@pytest.mark.asyncio
async def test_strategy_can_disable_popular_fallback(monkeypatch):
    from app.schemas.recommend import RecommendationResult, RecommendationStrategyConfig

    async def fake_semantic_recommend(conversation_history, limit=5, db=None, slots=None, profile=None, config=None):
        return RecommendationResult(
            strategy="semantic",
            reason="没有召回结果。",
            products=[],
            alternatives=[],
        )

    async def fake_top_n(db=None, category="", limit=5):
        raise AssertionError("fallback_strategy=none 时不应回退热门")

    monkeypatch.setattr("app.services.recommend.strategies.llm_recommender.recommend", fake_semantic_recommend)
    monkeypatch.setattr("app.services.recommend.strategies.hot_recommender.top_n", fake_top_n)

    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="推荐手机")],
        slots={"product_name": "手机", "category": "3C数码"},
        limit=5,
        strategy_config=RecommendationStrategyConfig(fallback_strategy="none"),
    )

    result = await recommend(req=req, db=object())

    assert result.strategy == "semantic"
    assert result.products == []
    assert result.alternatives == []
    assert result.debug_info.route_reason == "语义推荐为空，配置禁止热门回退"


@pytest.mark.asyncio
async def test_strategy_does_not_fallback_to_popular_for_clear_semantic_miss(monkeypatch):
    from app.schemas.recommend import NeedTags, RecommendationResult

    async def fake_semantic_recommend(conversation_history, limit=5, db=None, slots=None, profile=None, config=None):
        return RecommendationResult(
            strategy="semantic",
            reason="没有召回结果。",
            need_tags=NeedTags(category_intent="食品零食"),
            products=[],
            alternatives=[],
        )

    async def fake_top_n(db=None, category="", limit=5):
        raise AssertionError("明确语义需求召回为空时不应回退热门")

    monkeypatch.setattr("app.services.recommend.strategies.llm_recommender.recommend", fake_semantic_recommend)
    monkeypatch.setattr("app.services.recommend.strategies.hot_recommender.top_n", fake_top_n)

    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="推荐零食")],
        slots={"category": "食品"},
        limit=5,
    )

    result = await recommend(req=req, db=object())

    assert result.strategy == "semantic"
    assert result.products == []
    assert result.alternatives == []
    assert result.need_tags.category_intent == "食品零食"
    assert result.debug_info.route_reason == "语义推荐为空，明确需求不回退热门"


@pytest.mark.asyncio
async def test_strategy_routes_category_only_query_to_semantic():
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="有没有零食")],
        limit=3,
    )

    result = await recommend(req=req, db=None)

    assert result.strategy == "semantic"
    assert result.need_tags.category_intent == "食品零食"
    assert result.products == []


@pytest.mark.asyncio
async def test_strategy_routes_related_query_to_collaborative():
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="这个101有没有类似款")],
        limit=3,
    )

    result = await recommend(req=req, db=None)

    assert result.strategy == "collaborative"
    assert result.products == []
    assert result.debug_info.route_reason == "识别到类似款或搭配款需求，但暂无关联商品"


@pytest.mark.asyncio
async def test_strategy_does_not_route_price_context_to_related(monkeypatch):
    captured = {}

    async def fake_related(db=None, product_id=0, limit=5):
        raise AssertionError("只有出现类似款、搭配款等明确关系词时才应走关联推荐")

    async def fake_semantic_recommend(conversation_history, limit=5, db=None, slots=None, profile=None, config=None):
        from app.schemas.recommend import RecommendationResult

        captured["slots"] = slots
        return RecommendationResult(
            strategy="semantic",
            reason="ok",
            products=[],
        )

    monkeypatch.setattr("app.services.recommend.strategies.collaborative.related", fake_related)
    monkeypatch.setattr("app.services.recommend.strategies.llm_recommender.recommend", fake_semantic_recommend)
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="推荐500以内的耳机")],
        current_query="这个价位推荐手机",
        slots={"category": "3C数码", "product_name": "耳机", "price_max": 500},
        limit=3,
    )

    result = await recommend(req=req, db=object())

    assert result.strategy == "semantic"
    assert captured["slots"]["product_name"] == "手机"
    assert captured["slots"]["price_max"] == 500


@pytest.mark.asyncio
async def test_strategy_uses_inline_product_id_for_related_query(monkeypatch):
    from app.schemas.recommend import RecommendedProduct

    called = {}

    async def fake_related(db=None, product_id=0, limit=5):
        called["product_id"] = product_id
        return [
            RecommendedProduct(
                product_id=201,
                name="类似商品",
                category="3C数码",
                price=199,
                description="与当前商品类似",
            )
        ]

    monkeypatch.setattr("app.services.recommend.strategies.collaborative.related", fake_related)
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="这个101有没有类似款")],
        limit=3,
    )

    result = await recommend(req=req, db=object())

    assert called["product_id"] == 101
    assert [product.product_id for product in result.products] == [201]


@pytest.mark.asyncio
async def test_strategy_uses_recent_product_context_for_related_query(monkeypatch):
    from app.schemas.recommend import RecommendedProduct

    called = {}

    async def fake_related(db=None, product_id=0, limit=5):
        called["product_id"] = product_id
        return [
            RecommendedProduct(
                product_id=202,
                name="搭配商品",
                category="3C数码",
                price=99,
                description="适合搭配当前商品",
            )
        ]

    monkeypatch.setattr("app.services.recommend.strategies.collaborative.related", fake_related)
    req = PersonalizedRequest(
        conversation_history=[
            ChatMessage(role="assistant", content="为你推荐了这款通勤耳机"),
            ChatMessage(role="user", content="这个有没有类似款"),
        ],
        slots={"recent_product_ids": [101]},
        limit=3,
    )

    result = await recommend(req=req, db=object())

    assert called["product_id"] == 101
    assert result.strategy == "collaborative"
    assert [product.product_id for product in result.products] == [202]


@pytest.mark.asyncio
async def test_strategy_does_not_treat_budget_as_related_product_id(monkeypatch):
    from app.schemas.recommend import RecommendedProduct

    called = {}

    async def fake_related(db=None, product_id=0, limit=5):
        called["product_id"] = product_id
        return [
            RecommendedProduct(
                product_id=203,
                name="预算内类似商品",
                category="3C数码",
                price=899,
                description="适合替代当前商品",
            )
        ]

    monkeypatch.setattr("app.services.recommend.strategies.collaborative.related", fake_related)
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="assistant", content="为你推荐了这款耳机")],
        current_query="1000以内有没有类似款",
        slots={"recent_product_ids": [101]},
        limit=3,
    )

    result = await recommend(req=req, db=object())

    assert called["product_id"] == 101
    assert [product.product_id for product in result.products] == [203]
