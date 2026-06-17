from app.services.recommend.mock_catalog import MOCK_PRODUCTS, find_product, list_products


def test_mock_catalog_has_enterprise_demo_coverage():
    categories = {item["category"] for item in MOCK_PRODUCTS}

    assert len(MOCK_PRODUCTS) >= 24
    assert {"礼品", "3C数码", "家居百货", "食品零食"}.issubset(categories)


def test_list_products_can_filter_by_category_and_limit():
    products = list_products(category="礼品", limit=3)

    assert len(products) == 3
    assert all(product.category == "礼品" for product in products)


def test_find_product_returns_normalized_product():
    product = find_product(101)

    assert product is not None
    assert product.product_id == 101
    assert product.name
    assert product.tags
