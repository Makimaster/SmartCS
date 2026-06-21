from app.schemas.recommend import NeedTags, RecommendedProduct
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
