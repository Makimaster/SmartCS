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
async def test_hot_recommender_does_not_fall_back_to_mock_when_db_empty():
    products = await hot_recommender.top_n(db=FakeSession([]), category="礼品", limit=2)

    assert products == []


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


@pytest.mark.asyncio
async def test_semantic_recommender_works_without_internal_llm_need_extraction():
    result = await llm_recommender.recommend(
        [{"role": "user", "content": "帮我再重新推荐一个充电器"}],
        limit=2,
        db=FakeSession([_product(1, "快充充电器", "3C数码", sales_count=100)]),
    )

    assert result.products
    assert result.need_tags.category_intent == "3C数码"


@pytest.mark.asyncio
async def test_semantic_recommender_does_not_filter_real_db_by_virtual_gift_category(monkeypatch):
    seen = {}

    async def fake_search(query, limit=5, category=None):
        seen["category"] = category
        return [
            RecommendedProduct(
                product_id=701,
                name="送礼手机",
                category="3C数码",
                price=999,
                description="适合送礼的手机",
            ),
        ]

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "预算1000送男朋友"}],
        limit=3,
        db=object(),
    )

    assert seen["category"] is None
    assert [product.product_id for product in result.products] == [701]


@pytest.mark.asyncio
async def test_semantic_recommender_uses_request_slots_without_llm_extraction(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=801,
                name="千元手机",
                category="3C数码",
                price=999,
                description="千元价位手机",
            ),
        ]

    assert not hasattr(llm_recommender, "_llm_extract_needs")
    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "预算1000送男朋友，推荐几款手机"}],
        limit=3,
        db=object(),
        slots={
            "product_name": "手机",
            "category": "3C",
            "price_max": 1000,
        },
    )

    assert result.products[0].product_id == 801
    assert result.need_tags.category_intent == "3C数码"
    assert result.need_tags.budget_max == 1000


@pytest.mark.asyncio
async def test_semantic_recommender_filters_vector_results_by_budget(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=901,
                name="预算内手机",
                category="3C数码",
                price=999,
                description="预算内",
            ),
            RecommendedProduct(
                product_id=902,
                name="超预算手机",
                category="3C数码",
                price=2999,
                description="超预算",
            ),
        ]

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "预算1000推荐手机"}],
        limit=5,
        db=object(),
        slots={
            "product_name": "手机",
            "category": "3C",
            "price_max": 1000,
        },
    )

    assert [product.product_id for product in result.products] == [901]
