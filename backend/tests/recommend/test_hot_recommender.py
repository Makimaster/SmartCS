import pytest

from app.models.product import Product
from app.services.recommend.hot_recommender import top_n


class FakeScalarResult:
    def __init__(self, items):
        self.items = items

    def all(self):
        return self.items


class FakeResult:
    def __init__(self, items):
        self.items = items

    def scalars(self):
        return FakeScalarResult(self.items)


class FakeSession:
    def __init__(self, items):
        self.items = items

    async def execute(self, statement):
        return FakeResult(self.items)


def _product(product_id: int, stock: int, sales_count: int) -> Product:
    return Product(
        id=product_id,
        name=f"商品{product_id}",
        category="食品",
        price=99.0,
        stock=stock,
        sales_count=sales_count,
        description="测试商品",
        image_url=None,
    )


@pytest.mark.asyncio
async def test_top_n_returns_empty_without_real_product_source():
    products = await top_n(db=None, category="", limit=3)

    assert products == []


@pytest.mark.asyncio
async def test_top_n_does_not_use_mock_category_fallback_without_db():
    products = await top_n(db=None, category="礼品", limit=5)

    assert products == []


@pytest.mark.asyncio
async def test_top_n_filters_out_of_stock_real_products():
    db = FakeSession([
        _product(1, stock=0, sales_count=999),
        _product(2, stock=5, sales_count=10),
    ])

    products = await top_n(db=db, category="食品", limit=5)

    assert [product.product_id for product in products] == [2]
    assert products[0].stock == 5
