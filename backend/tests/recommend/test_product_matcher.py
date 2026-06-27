from app.schemas.recommend import RecommendedProduct
from app.services.recommend.product_matcher import (
    explicit_product_name,
    filter_by_product_name,
    is_strong_product_object_match,
)


def _product(
    product_id: int,
    name: str,
    description: str = "",
    tags: list[str] | None = None,
) -> RecommendedProduct:
    return RecommendedProduct(
        product_id=product_id,
        name=name,
        category="3C数码",
        price=99,
        description=description,
        tags=tags or [],
    )


def test_explicit_product_name_prefers_slots_then_longest_keyword():
    assert explicit_product_name({"product_name": "手机"}, "推荐智能手机") == "手机"
    assert explicit_product_name({}, "推荐智能手机") == "智能手机"


def test_strong_product_match_accepts_real_subject_product_names():
    product = _product(1, "华为 智能手机 8GB+256GB", "长续航拍照手机")

    assert is_strong_product_object_match(product, "手机") is True


def test_strong_product_match_rejects_accessories_for_subject_product():
    products = [
        _product(1, "华为 智能手机 8GB+256GB", "长续航拍照手机"),
        _product(2, "透明手机壳", "防摔保护壳", ["配件"]),
        _product(3, "折叠手机支架", "桌面支架", ["配件"]),
    ]

    filtered = filter_by_product_name(products, "手机")

    assert [product.product_id for product in filtered] == [1]


def test_filter_by_product_name_uses_description_only_when_name_has_no_matches():
    products = [
        _product(1, "通勤好物", "适合手机重度用户"),
        _product(2, "蓝牙耳机", "适合通勤"),
    ]

    filtered = filter_by_product_name(products, "手机")

    assert [product.product_id for product in filtered] == [1]
