from app.schemas.recommend import NeedTags, RecommendedProduct, RecommendationStrategyConfig
from app.services.recommend.scoring import budget_matches, rank_by_tags, tag_overlap_score


def make_product(product_id: int, price: float, tags: list[str]) -> RecommendedProduct:
    return RecommendedProduct(
        product_id=product_id,
        name=f"商品{product_id}",
        category="礼品",
        price=price,
        description="测试商品",
        tags=tags,
    )


def make_category_product(
    product_id: int,
    category: str,
    price: float,
    tags: list[str],
    score: float = 0,
) -> RecommendedProduct:
    return RecommendedProduct(
        product_id=product_id,
        name=f"商品{product_id}",
        category=category,
        price=price,
        description="测试商品",
        tags=tags,
        score=score,
    )


def test_budget_matches_open_and_closed_ranges():
    product = make_product(1, 188, ["送女友"])

    assert budget_matches(product, NeedTags(budget_min=150, budget_max=250)) is True
    assert budget_matches(product, NeedTags(budget_max=100)) is False
    assert budget_matches(product, NeedTags()) is True


def test_tag_overlap_score_uses_need_tags():
    product = make_product(1, 188, ["送女友", "精致", "生日"])
    needs = NeedTags(gift_for="女朋友", style="精致", scenario="生日", must_have=["高颜值"])

    assert tag_overlap_score(product, needs) >= 2


def test_rank_by_tags_filters_budget_and_sorts_score():
    products = [
        make_product(1, 300, ["送女友", "精致"]),
        make_product(2, 188, ["送女友", "精致", "生日"]),
        make_product(3, 59, ["学生党", "宿舍"]),
    ]
    needs = NeedTags(gift_for="女朋友", style="精致", scenario="生日", budget_max=250)

    ranked = rank_by_tags(products, needs, limit=2)

    assert [item.product_id for item in ranked] == [2, 3]
    assert ranked[0].score > ranked[1].score


def test_rank_by_tags_uses_budget_utilization_for_high_budget():
    products = [
        make_product(1, 129, ["长辈", "实用"]),
        make_product(2, 2399, ["长辈", "实用"]),
    ]
    needs = NeedTags(gift_for="爸爸", scenario="送礼", budget_max=3000)

    ranked = rank_by_tags(products, needs, limit=2)

    assert [item.product_id for item in ranked] == [2, 1]
    assert ranked[0].score > ranked[1].score


def test_rank_by_tags_filters_avoided_terms():
    products = [
        make_category_product(1, "美妆护肤", 199, ["送女友", "口红", "精致"]),
        make_category_product(2, "美妆护肤", 188, ["送女友", "香氛", "精致"]),
    ]
    needs = NeedTags(gift_for="女朋友", style="精致", category_intent="美妆护肤", avoid=["口红"])

    ranked = rank_by_tags(products, needs, limit=2)

    assert [item.product_id for item in ranked] == [2]


def test_rank_by_tags_prefers_budget_category_and_tag_match():
    needs = NeedTags(
        budget_min=100,
        budget_max=200,
        category_intent="食品零食",
        scenario="办公室",
        must_have=["健康"],
    )
    products = [
        make_category_product(1, "3C数码", 188, ["办公室"], score=20),
        make_category_product(2, "食品零食", 128, ["办公室", "健康"], score=1),
        make_category_product(3, "食品零食", 299, ["办公室", "健康"], score=1),
    ]

    ranked = rank_by_tags(products, needs, limit=3)

    assert [item.product_id for item in ranked] == [2, 1]
    assert ranked[0].score > ranked[1].score


def test_rank_by_tags_filters_out_of_stock_products():
    needs = NeedTags(category_intent="食品零食")
    products = [
        make_category_product(1, "食品零食", 99, ["零食"], score=10).model_copy(update={"stock": 0}),
        make_category_product(2, "食品零食", 99, ["零食"], score=1).model_copy(update={"stock": 5}),
    ]

    ranked = rank_by_tags(products, needs, limit=2)

    assert [item.product_id for item in ranked] == [2]


def test_rank_by_tags_respects_strategy_config_filter_switches():
    needs = NeedTags(category_intent="食品零食", budget_max=100)
    products = [
        make_category_product(1, "食品零食", 199, ["零食"], score=1).model_copy(update={"stock": 0}),
        make_category_product(2, "食品零食", 99, ["零食"], score=0).model_copy(update={"stock": 5}),
    ]

    ranked = rank_by_tags(
        products,
        needs,
        limit=2,
        config=RecommendationStrategyConfig(
            enable_budget_filter=False,
            enable_stock_filter=False,
        ),
    )

    assert {item.product_id for item in ranked} == {1, 2}


def test_rank_by_tags_default_weights_prefer_semantic_match_over_popularity():
    needs = NeedTags(category_intent="食品零食", scenario="办公室", must_have=["健康"])
    products = [
        make_category_product(1, "3C数码", 99, [], score=1000),
        make_category_product(2, "食品零食", 99, ["办公室", "健康"], score=0),
    ]

    ranked = rank_by_tags(products, needs, limit=2)

    assert [item.product_id for item in ranked] == [2, 1]


def test_rank_by_tags_popular_weight_can_prioritize_hot_items():
    needs = NeedTags(category_intent="食品零食", scenario="办公室", must_have=["健康"])
    products = [
        make_category_product(1, "3C数码", 99, [], score=1000),
        make_category_product(2, "食品零食", 99, ["办公室", "健康"], score=0),
    ]

    ranked = rank_by_tags(
        products,
        needs,
        limit=2,
        config=RecommendationStrategyConfig(
            semantic_weight=0.1,
            popular_weight=0.9,
            collaborative_weight=0.0,
        ),
    )

    assert [item.product_id for item in ranked] == [1, 2]


def test_rank_by_tags_uses_profile_as_weak_signal_when_need_is_broad():
    needs = NeedTags()
    products = [
        make_category_product(1, "3C数码", 199, [], score=0),
        make_category_product(2, "食品", 99, [], score=0),
    ]

    ranked = rank_by_tags(
        products,
        needs,
        limit=2,
        profile={"preferred_categories": ["食品"]},
    )

    assert [item.product_id for item in ranked] == [2, 1]
    assert ranked[0].score > ranked[1].score


def test_rank_by_tags_matches_profile_category_aliases():
    needs = NeedTags()
    products = [
        make_category_product(1, "3C数码", 199, [], score=0),
        make_category_product(2, "食品零食", 99, [], score=0),
    ]

    ranked = rank_by_tags(
        products,
        needs,
        limit=2,
        profile={"preferred_categories": ["食品"]},
    )

    assert [item.product_id for item in ranked] == [2, 1]
    assert ranked[0].score > ranked[1].score
