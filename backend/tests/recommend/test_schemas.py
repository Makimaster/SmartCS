from app.schemas.recommend import (
    ChatMessage,
    NeedTags,
    PersonalizedRequest,
    RecommendedProduct,
    RecommendationDebugInfo,
    RecommendationResult,
    RecommendationStrategyConfig,
)


def test_personalized_request_defaults():
    req = PersonalizedRequest(
        conversation_history=[ChatMessage(role="user", content="预算200送女朋友")]
    )

    assert req.current_query is None
    assert req.user_id is None
    assert req.scene == "chat"
    assert req.limit == 5
    assert req.category is None
    assert req.price_min is None
    assert req.price_max is None


def test_recommendation_strategy_config_defaults():
    config = RecommendationStrategyConfig()

    assert config.scene == "chat"
    assert config.semantic_weight == 0.6
    assert config.popular_weight == 0.2
    assert config.collaborative_weight == 0.2
    assert config.enable_budget_filter is True
    assert config.enable_stock_filter is True
    assert config.fallback_strategy == "popular"


def test_recommendation_result_serializes_contract_fields():
    result = RecommendationResult(
        strategy="semantic",
        reason="根据你的预算和送礼场景推荐。",
        need_tags=NeedTags(gift_for="女朋友", budget_min=150, budget_max=250),
        products=[
            RecommendedProduct(
                product_id=101,
                name="香薰蜡烛礼盒",
                category="礼品",
                price=188,
                description="小众香型，适合纪念日赠礼",
                tags=["送女友", "精致"],
                image_url="https://example.com/101.png",
                score=0.92,
                reason="预算合适，风格精致。",
                stock=12,
            )
        ],
        alternatives=[
            RecommendedProduct(
                product_id=202,
                name="无线蓝牙耳机",
                category="3C数码",
                price=199,
                description="可作为相近数码替代方向",
                reason="同属数码类目，可作为替代参考。",
            )
        ],
        debug_info=RecommendationDebugInfo(
            fallback=False,
            retrieval_count=10,
            filtered_count=1,
            route_reason="semantic需求明确",
        ),
    )

    payload = result.model_dump()

    assert payload["request_id"].startswith("rec_")
    assert payload["strategy"] == "semantic"
    assert payload["need_tags"]["gift_for"] == "女朋友"
    assert payload["products"][0]["product_id"] == 101
    assert payload["alternatives"][0]["product_id"] == 202
    assert payload["products"][0]["stock"] == 12
    assert payload["debug_info"]["fallback"] is False
