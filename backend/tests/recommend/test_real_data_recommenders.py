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
async def test_collaborative_does_not_fall_back_to_mock_without_db():
    products = await collaborative.related(db=None, product_id=101, limit=3)

    assert products == []


@pytest.mark.asyncio
async def test_semantic_recommender_does_not_fall_back_to_mock_without_db():
    result = await llm_recommender.recommend(
        [{"role": "user", "content": "送女朋友礼物，预算200左右，精致一点"}],
        limit=3,
        db=None,
    )

    assert result.strategy == "semantic"
    assert result.products == []
    assert result.need_tags.gift_for == "女朋友"
    assert result.debug_info.route_reason == "用户需求可结构化，但缺少真实商品源"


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
async def test_semantic_recommender_works_without_internal_llm_need_extraction(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return []

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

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
async def test_semantic_recommender_uses_avoid_terms_from_slots(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=811,
                name="精致口红礼盒",
                category="美妆",
                price=199,
                description="适合送礼的口红",
                tags=["精致", "口红"],
            ),
            RecommendedProduct(
                product_id=812,
                name="精致香氛礼盒",
                category="美妆",
                price=188,
                description="适合送礼的香氛",
                tags=["精致", "香氛"],
            ),
        ]

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "送女朋友礼物"}],
        limit=5,
        db=object(),
        slots={
            "category": "美妆",
            "gift_for": "女朋友",
            "style": "精致",
            "avoid": ["口红"],
        },
    )

    assert result.need_tags.avoid == ["口红"]
    assert [product.product_id for product in result.products] == [812]


@pytest.mark.asyncio
async def test_semantic_recommender_uses_structured_preference_slots_for_ranking(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=821,
                name="普通零食",
                category="食品",
                price=59,
                description="日常零食",
                tags=["零食"],
                score=10,
            ),
            RecommendedProduct(
                product_id=822,
                name="办公室健康坚果",
                category="食品",
                price=69,
                description="适合办公室分享的健康零食",
                tags=["办公室", "健康", "零食"],
                score=1,
            ),
        ]

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "推荐一些"}],
        limit=5,
        db=object(),
        slots={
            "category": "食品",
            "scenario": "办公室",
            "must_have": ["健康"],
        },
    )

    assert result.need_tags.scenario == "办公室"
    assert result.need_tags.must_have == ["健康"]
    assert [product.product_id for product in result.products] == [822, 821]


@pytest.mark.asyncio
async def test_semantic_recommender_deduplicates_preference_slots(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=823,
                name="办公室高颜值零食",
                category="食品",
                price=69,
                description="高颜值零食",
                tags=["办公室", "高颜值", "零食"],
            ),
        ]

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "推荐办公室高颜值零食"}],
        limit=5,
        db=object(),
        slots={
            "category": "食品",
            "scenario": "办公室",
            "must_have": ["高颜值"],
        },
    )

    assert result.need_tags.must_have == ["高颜值"]


@pytest.mark.asyncio
async def test_semantic_recommender_uses_age_group_slot_for_ranking(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=831,
                name="普通宿舍好物",
                category="家居",
                price=59,
                description="宿舍收纳",
                tags=["宿舍"],
                score=10,
            ),
            RecommendedProduct(
                product_id=832,
                name="学生党宿舍台灯",
                category="家居",
                price=69,
                description="适合学生宿舍",
                tags=["学生党", "宿舍"],
                score=1,
            ),
        ]

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "推荐一些宿舍用品"}],
        limit=5,
        db=object(),
        slots={
            "category": "家居",
            "scenario": "宿舍",
            "age_group": "学生党",
        },
    )

    assert result.need_tags.age_group == "学生党"
    assert [product.product_id for product in result.products] == [832, 831]


@pytest.mark.asyncio
async def test_semantic_recommender_reason_uses_description_match(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=841,
                name="轻便蓝牙耳机",
                category="3C数码",
                price=199,
                description="适合通勤路上听歌",
                tags=[],
            ),
        ]

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "推荐通勤耳机"}],
        limit=5,
        db=object(),
        slots={
            "category": "3C数码",
            "product_name": "耳机",
            "scenario": "通勤",
        },
    )

    assert result.products[0].reason == "适合通勤场景"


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


@pytest.mark.asyncio
async def test_semantic_recommender_does_not_merge_hot_candidates_when_vector_results_are_insufficient(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=950,
                name="向量办公室坚果",
                category="食品",
                price=99,
                description="适合办公室分享",
                tags=["办公室", "零食"],
            ),
        ]

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    db = FakeSession(
        [
            _product(950, "向量办公室坚果", "食品", sales_count=100),
            _product(951, "热门办公室饼干", "食品", sales_count=90),
        ]
    )

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "推荐办公室零食"}],
        limit=2,
        db=db,
        slots={
            "category": "食品",
        },
    )

    assert [product.product_id for product in result.products] == [950]
    assert result.debug_info.route_reason == "Milvus 商品向量语义召回"
    assert db.statements == []


@pytest.mark.asyncio
async def test_semantic_recommender_returns_only_vector_hits_without_db_fill(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=955,
                name="向量召回单品",
                category="食品",
                price=59,
                description="向量只召回一个商品",
            ),
        ]

    db = FakeSession([_product(956, "真实表补齐商品", "食品", sales_count=100)])
    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "推荐零食"}],
        limit=5,
        db=db,
        slots={
            "category": "食品",
        },
    )

    assert [product.product_id for product in result.products] == [955]
    assert result.debug_info.retrieval_count == 1
    assert result.debug_info.filtered_count == 1
    assert db.statements == []


@pytest.mark.asyncio
async def test_semantic_recommender_does_not_hot_merge_by_explicit_product_name(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=960,
                name="智能手机",
                category="3C数码",
                price=999,
                description="日常使用手机",
                tags=["手机"],
            ),
        ]

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "推荐手机"}],
        limit=2,
        db=FakeSession(
            [
                _product(961, "无线蓝牙耳机", "3C数码", sales_count=100),
                _product(962, "备用手机", "3C数码", sales_count=90),
            ]
        ),
        slots={
            "product_name": "手机",
            "category": "3C数码",
        },
    )

    assert [product.product_id for product in result.products] == [960]


@pytest.mark.asyncio
async def test_semantic_recommender_does_not_hot_merge_by_explicit_category(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=970,
                name="办公室坚果",
                category="食品",
                price=99,
                description="适合办公室分享",
                tags=["办公室", "零食"],
            ),
        ]

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "推荐办公室零食"}],
        limit=2,
        db=FakeSession(
            [
                _product(971, "无线蓝牙耳机", "3C数码", sales_count=100),
                _product(972, "办公室饼干", "食品", sales_count=90),
            ]
        ),
        slots={
            "category": "食品",
        },
    )

    assert [product.product_id for product in result.products] == [970]


@pytest.mark.asyncio
async def test_semantic_recommender_filters_vector_results_by_product_name(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=1001,
                name="蓝牙耳机",
                category="3C数码",
                price=299,
                description="适合通勤",
            ),
            RecommendedProduct(
                product_id=1002,
                name="智能手机",
                category="3C数码",
                price=999,
                description="适合日常使用",
            ),
        ]

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "给我推荐几款手机"}],
        limit=5,
        db=object(),
        slots={
            "product_name": "手机",
            "category": "3C数码",
        },
    )

    assert [product.product_id for product in result.products] == [1002]


@pytest.mark.asyncio
async def test_semantic_recommender_matches_real_phone_names_without_accessories(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=1008,
                name="华为 智能手机 8GB+256GB",
                category="3C数码",
                price=2499,
                description="长续航拍照手机",
            ),
            RecommendedProduct(
                product_id=1009,
                name="透明手机壳",
                category="3C数码",
                price=39,
                description="防摔保护壳",
                tags=["配件"],
            ),
        ]

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "推荐手机"}],
        limit=5,
        db=object(),
        slots={
            "product_name": "手机",
            "category": "3C数码",
        },
    )

    assert [product.product_id for product in result.products] == [1008]


@pytest.mark.asyncio
async def test_semantic_recommender_returns_empty_when_explicit_product_name_has_no_match(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=1003,
                name="蓝牙耳机",
                category="3C数码",
                price=299,
                description="适合通勤",
            ),
        ]

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "给我推荐几款手机"}],
        limit=5,
        db=object(),
        slots={
            "product_name": "手机",
            "category": "3C数码",
        },
    )

    assert result.products == []
    assert [product.product_id for product in result.alternatives] == [1003]
    assert result.debug_info.route_reason == "显式商品对象未命中，拒绝返回不相关商品"


@pytest.mark.asyncio
async def test_semantic_recommender_does_not_treat_accessories_as_explicit_product_match(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=1013,
                name="透明手机壳",
                category="3C数码",
                price=39,
                description="防摔保护壳",
                tags=["配件"],
            ),
            RecommendedProduct(
                product_id=1014,
                name="折叠手机支架",
                category="3C数码",
                price=29,
                description="桌面支架",
                tags=["配件"],
            ),
            RecommendedProduct(
                product_id=1015,
                name="蓝牙耳机",
                category="3C数码",
                price=199,
                description="通勤听歌",
                tags=["耳机"],
            ),
        ]

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "给我推荐几款手机"}],
        limit=5,
        db=object(),
        slots={
            "product_name": "手机",
            "category": "3C数码",
        },
    )

    assert result.products == []
    assert [product.product_id for product in result.alternatives] == [1013, 1014, 1015]
    assert result.debug_info.route_reason == "显式商品对象未命中，拒绝返回不相关商品"


@pytest.mark.asyncio
async def test_semantic_recommender_filters_hot_fallback_by_explicit_product_name(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return []

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "给我推荐几款手机"}],
        limit=5,
        db=FakeSession([_product(1004, "蓝牙耳机", "3C数码", sales_count=200)]),
        slots={
            "product_name": "手机",
            "category": "3C数码",
        },
    )

    assert result.products == []
    assert result.debug_info.route_reason == "显式商品对象未命中，拒绝返回不相关商品"


@pytest.mark.asyncio
async def test_semantic_recommender_uses_keyword_db_recall_when_vector_is_empty(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return []

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "推荐手机"}],
        limit=2,
        db=FakeSession(
            [
                _product(1020, "无线蓝牙耳机", "3C数码", sales_count=999),
                _product(1021, "智能手机", "3C数码", sales_count=10),
            ]
        ),
        slots={
            "category": "3C数码",
        },
    )

    assert [product.product_id for product in result.products] == [1021]
    assert result.debug_info.route_reason == "真实商品表关键词/类目召回"


@pytest.mark.asyncio
async def test_semantic_recommender_uses_category_db_recall_when_vector_is_empty(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return []

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "推荐一下"}],
        limit=2,
        db=FakeSession(
            [
                _product(1022, "类目召回坚果", "食品", sales_count=20),
                _product(1023, "类目召回饼干", "食品", sales_count=10),
            ]
        ),
        slots={
            "category": "食品",
        },
    )

    assert [product.product_id for product in result.products] == [1022, 1023]
    assert result.debug_info.route_reason == "真实商品表关键词/类目召回"


@pytest.mark.asyncio
async def test_semantic_recommender_does_not_call_hot_recommender_as_fallback(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return []

    async def fail_hot_top_n(db=None, category="", limit=5):
        raise AssertionError("语义推荐不应调用热门推荐兜底")

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)
    monkeypatch.setattr("app.services.recommend.hot_recommender.top_n", fail_hot_top_n)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "推荐手机"}],
        limit=2,
        db=FakeSession([_product(1031, "智能手机", "3C数码", sales_count=10)]),
        slots={"category": "3C数码"},
    )

    assert [product.product_id for product in result.products] == [1031]


@pytest.mark.asyncio
async def test_semantic_recommender_filters_vector_results_by_explicit_category(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=1005,
                name="无线蓝牙耳机",
                category="3C数码",
                price=199,
                description="适合通勤",
            ),
            RecommendedProduct(
                product_id=1006,
                name="办公室坚果",
                category="食品零食",
                price=99,
                description="适合办公室分享",
            ),
        ]

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "推荐办公室吃的"}],
        limit=5,
        db=object(),
        slots={
            "category": "食品",
        },
    )

    assert [product.product_id for product in result.products] == [1006]


@pytest.mark.asyncio
async def test_semantic_recommender_returns_empty_when_explicit_category_has_no_match(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=1007,
                name="无线蓝牙耳机",
                category="3C数码",
                price=199,
                description="适合通勤",
            ),
        ]

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "推荐办公室吃的"}],
        limit=5,
        db=object(),
        slots={
            "category": "食品",
        },
    )

    assert result.products == []
    assert [product.product_id for product in result.alternatives] == [1007]
    assert result.debug_info.route_reason == "显式品类未命中，拒绝返回跨品类商品"


@pytest.mark.asyncio
async def test_semantic_recommender_reranks_vector_results_by_need_match(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=1101,
                name="高分但不匹配商品",
                category="3C数码",
                price=188,
                description="普通商品",
                tags=[],
                score=20,
            ),
            RecommendedProduct(
                product_id=1102,
                name="办公室健康零食",
                category="食品零食",
                price=128,
                description="适合办公室分享的健康零食",
                tags=["办公室", "健康", "零食"],
                score=1,
            ),
        ]

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "推荐办公室吃的健康零食，预算200以内"}],
        limit=5,
        db=object(),
        slots={
            "category": "食品",
            "price_max": 200,
        },
    )

    assert [product.product_id for product in result.products] == [1102]
    assert result.products[0].score > 0


@pytest.mark.asyncio
async def test_semantic_recommender_uses_profile_as_weak_ranking_signal(monkeypatch):
    async def fake_search(query, limit=5, category=None):
        return [
            RecommendedProduct(
                product_id=1201,
                name="通勤耳机",
                category="3C数码",
                price=199,
                description="适合通勤",
                tags=["通勤"],
                score=1,
            ),
            RecommendedProduct(
                product_id=1202,
                name="通勤坚果",
                category="食品",
                price=99,
                description="适合通勤路上携带",
                tags=["通勤"],
                score=1,
            ),
        ]

    monkeypatch.setattr(llm_recommender.product_embedding, "search_products", fake_search)

    result = await llm_recommender.recommend(
        [{"role": "user", "content": "推荐一些通勤用的东西"}],
        limit=5,
        db=object(),
        profile={"preferred_categories": ["食品"]},
    )

    assert [product.product_id for product in result.products] == [1202, 1201]
