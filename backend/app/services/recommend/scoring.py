"""推荐排序与过滤工具函数。"""
from app.schemas.recommend import NeedTags, RecommendedProduct

GIFT_FOR_ALIASES = {
    "女朋友": ["送女友", "女生", "情侣"],
    "男朋友": ["送男友", "男生", "情侣"],
    "爸爸": ["长辈", "实用"],
    "妈妈": ["长辈", "实用"],
    "长辈": ["长辈", "实用"],
}


def budget_matches(product: RecommendedProduct, needs: NeedTags) -> bool:
    if needs.budget_min is not None and product.price < needs.budget_min:
        return False
    if needs.budget_max is not None and product.price > needs.budget_max:
        return False
    return True


def need_keywords(needs: NeedTags) -> set[str]:
    words: set[str] = set()
    for value in [needs.style, needs.scenario, needs.category_intent, needs.gender_target, needs.age_group]:
        if value:
            words.add(value)
    if needs.gift_for:
        words.add(needs.gift_for)
        words.update(GIFT_FOR_ALIASES.get(needs.gift_for, []))
    words.update(needs.must_have)
    return {word for word in words if word}


def tag_overlap_score(product: RecommendedProduct, needs: NeedTags) -> float:
    keywords = need_keywords(needs)
    if not keywords:
        return 0
    tag_set = set(product.tags)
    text = f"{product.name} {product.category} {product.description} {' '.join(product.tags)}"
    exact_hits = len(keywords & tag_set)
    text_hits = sum(1 for word in keywords if word in text and word not in tag_set)
    return float(exact_hits * 2 + text_hits)


def rank_by_tags(
    products: list[RecommendedProduct],
    needs: NeedTags,
    limit: int,
) -> list[RecommendedProduct]:
    scored: list[RecommendedProduct] = []
    for product in products:
        if not budget_matches(product, needs):
            continue
        score = tag_overlap_score(product, needs)
        scored.append(product.model_copy(update={"score": score}))
    scored.sort(key=lambda item: (item.score, -item.price), reverse=True)
    return scored[:limit]
