import pytest

from app.models.product import Product
from app.schemas.recommend import RecommendedProduct
from app.services.recommend import collaborative, hot_recommender, llm_recommender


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

    def all(self):
        return self.items


class FakeSession:
    def __init__(self, items):
        self.items = items
        self.statements = []

    async def execute(self, statement):
        self.statements.append(statement)
        return FakeResult(self.items)


def _product(product_id, name, category, sales_count=0, price=10.0):
    return Product(
        id=product_id,
        name=name,
        category=category,
        price=price,
        stock=10,
        sales_count=sales_count,
        description=f"{name} 描述",
        image_url=f"https://example.com/{product_id}.png",
    )


@pytest.mark.asyncio
async def test_hot_recommender_uses_real_products_when_db_available():
    db = FakeSession(
        [
            _product(2, "低销量商品", "礼品", sales_count=10),
            _product(1, "高销量商品", "礼品", sales_count=99),
        ]
    )

    products = await hot_recommender.top_n(db=db, category="礼品", limit=2)

    assert [product.product_id for product in products] == [1, 2]
    assert "真实销量" in products[0].reason


@pytest.mark.asyncio
async def test_collaborative_uses_order_item_cooccurrence_when_db_available():
    db = FakeSession(
        [
            (_product(202, "共现最多", "3C数码"), 5),
            (_product(203, "共现其次", "3C数码"), 2),
        ]
    )

    products = await collaborative.related(db=db, product_id=201, limit=2)

    assert [product.product_id for product in products] == [202, 203]
    assert products[0].score == 5
    assert "真实订单共现" in products[0].reason


@pytest.mark.asyncio
async def test_semantic_recommender_uses_product_vector_search_when_available(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=501,
                name="向量召回商品",
                category="礼品",
                price=88,
                description="向量召回商品 描述",
            ),
        ]

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "推荐适合送礼的精致商品，预算100以内"}],
        limit=3,
        db=object(),
    )

    assert [product.product_id for product in result.products] == [501]
    assert result.debug_info.route_reason == "Milvus 商品向量语义召回"
