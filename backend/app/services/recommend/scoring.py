"""推荐排序与过滤工具函数。"""
from app.schemas.recommend import NeedTags, RecommendedProduct, RecommendationStrategyConfig

GIFT_FOR_ALIASES = {
    "女朋友": ["送女友", "女生", "情侣"],
    "男朋友": ["送男友", "男生", "情侣"],
    "爸爸": ["长辈", "实用"],
    "妈妈": ["长辈", "实用"],
    "长辈": ["长辈", "实用"],
}
CATEGORY_EQUIVALENTS = [
    {"3C", "数码", "3C数码"},
    {"食品", "食品零食", "零食"},
    {"家居", "家居百货"},
    {"美妆", "美妆护肤"},
    {"服饰", "服饰配件"},
]


def budget_matches(product: RecommendedProduct, needs: NeedTags) -> bool:
    if needs.budget_min is not None and product.price < needs.budget_min:
        return False
    if needs.budget_max is not None and product.price > needs.budget_max:
        return False
    return True


def stock_available(product: RecommendedProduct) -> bool:
    return product.stock is None or product.stock > 0


def matches_avoid_terms(product: RecommendedProduct, needs: NeedTags) -> bool:
    if not needs.avoid:
        return False
    text = f"{product.name} {product.category} {product.description} {' '.join(product.tags)}"
    return any(term and term in text for term in needs.avoid)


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


def category_score(product: RecommendedProduct, needs: NeedTags) -> float:
    if not needs.category_intent:
        return 0
    return 4.0 if categories_match(needs.category_intent, product.category) else 0


def budget_utilization_score(product: RecommendedProduct, needs: NeedTags) -> float:
    if needs.budget_max is None or needs.budget_max <= 0:
        return 0
    utilization = product.price / needs.budget_max
    if utilization < 0.2:
        return 0
    if utilization <= 0.85:
        return utilization * 2
    if utilization <= 1:
        return 1.7 - ((utilization - 0.85) * 2)
    return 0


def popularity_score(product: RecommendedProduct) -> float:
    return min(max(product.score, 0), 1000) / 1000


def profile_score(product: RecommendedProduct, profile: dict | None) -> float:
    if not profile:
        return 0
    score = 0.0
    if any(categories_match(category, product.category) for category in (profile.get("preferred_categories") or [])):
        score += 1.0
    price_min = profile.get("price_min")
    price_max = profile.get("price_max")
    if price_min is not None and price_max is not None and price_min <= product.price <= price_max:
        score += 0.5
    return score


def categories_match(left: str | None, right: str | None) -> bool:
    if not left or not right:
        return False
    if left == right:
        return True
    for family in CATEGORY_EQUIVALENTS:
        if left in family and right in family:
            return True
    return False


def rank_by_tags(
    products: list[RecommendedProduct],
    needs: NeedTags,
    limit: int,
    profile: dict | None = None,
    config: RecommendationStrategyConfig | None = None,
) -> list[RecommendedProduct]:
    config = config or RecommendationStrategyConfig()
    scored: list[RecommendedProduct] = []
    for product in products:
        if config.enable_stock_filter and not stock_available(product):
            continue
        if matches_avoid_terms(product, needs):
            continue
        if config.enable_budget_filter and not budget_matches(product, needs):
            continue
        semantic = (
            category_score(product, needs)
            + tag_overlap_score(product, needs)
            + budget_utilization_score(product, needs)
            + profile_score(product, profile)
        )
        popular = popularity_score(product)
        score = (semantic * config.semantic_weight) + (popular * config.popular_weight)
        scored.append(product.model_copy(update={"score": score}))
    scored.sort(key=lambda item: (item.score, -item.price), reverse=True)
    return scored[:limit]
