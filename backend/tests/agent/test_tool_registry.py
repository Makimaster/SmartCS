"""工具注册表测试。"""
from app.services.agent import tool_registry


def test_all_tools_registered():
    names = set(tool_registry.TOOL_REGISTRY.keys())
    assert {
        "search_faq",
        "query_order",
        "track_logistics",
        "create_ticket",
        "recommend_products",
        "escalate_to_human",
    } <= names


def test_tool_specs_openai_format():
    specs = tool_registry.get_tool_specs()
    assert len(specs) >= 6
    for spec in specs:
        assert spec["type"] == "function"
        fn = spec["function"]
        assert "name" in fn and "description" in fn
        assert fn["parameters"]["type"] == "object"


async def test_recommend_tool_works_without_db():
    """推荐工具缺少数据库时仍返回稳定结构，但不混入 mock 商品。"""
    result = await tool_registry._recommend_products(
        {"query": "送女朋友的礼物 预算200"}, {"db": None}
    )
    assert result["request_id"].startswith("rec_")
    assert "products" in result
    assert result["products"] == []


async def test_recommend_tool_preserves_session_history(monkeypatch):
    from app.services.recommend import strategies

    captured = {}

    async def fake_recommend(req, db=None):
        captured["contents"] = [message.content for message in req.conversation_history]
        captured["current_query"] = req.current_query
        captured["user_id"] = req.user_id

        class FakeResult:
            def model_dump(self):
                return {"products": []}

        return FakeResult()

    monkeypatch.setattr(strategies, "recommend", fake_recommend)

    await tool_registry._recommend_products(
        {"query": "预算100以内", "limit": 3},
        {
            "db": None,
            "user_id": "13800000001",
            "history": [
                {"role": "user", "content": "我想买零食"},
                {"role": "assistant", "content": "可以，偏甜还是偏咸？"},
            ],
        },
    )

    assert captured["contents"] == ["我想买零食", "可以，偏甜还是偏咸？", "预算100以内"]
    assert captured["current_query"] == "预算100以内"
    assert captured["user_id"] == "13800000001"


async def test_recommend_tool_passes_intent_slots_to_recommender(monkeypatch):
    from app.services.recommend import strategies

    captured = {}

    async def fake_recommend(req, db=None):
        captured["slots"] = req.slots
        captured["category"] = req.category
        captured["price_max"] = req.price_max

        class FakeResult:
            def model_dump(self):
                return {"products": [{"product_id": 1, "name": "手机"}]}

        return FakeResult()

    monkeypatch.setattr(strategies, "recommend", fake_recommend)

    result = await tool_registry._recommend_products(
        {"query": "预算1000送男朋友，推荐几款手机", "limit": 3},
        {"db": object(), "history": [{"role": "user", "content": "预算1000送男朋友"}]},
    )

    assert result["products"]
    assert captured["slots"]["product_name"] == "手机"
    assert captured["category"] == "3C数码"
    assert captured["price_max"] == 1000


async def test_recommend_tool_prefers_current_intent_slots_over_context(monkeypatch):
    from app.services.recommend import strategies

    captured = {}

    async def fake_recommend(req, db=None):
        captured["slots"] = req.slots
        captured["category"] = req.category
        captured["price_max"] = req.price_max

        class FakeResult:
            def model_dump(self):
                return {"products": [{"product_id": 2, "name": "零食"}]}

        return FakeResult()

    monkeypatch.setattr(strategies, "recommend", fake_recommend)

    await tool_registry._recommend_products(
        {
            "query": "预算100以内",
            "limit": 3,
            "slots": {
                "category": "食品",
                "product_name": "零食",
                "price_max": 100,
            },
        },
        {
            "db": object(),
            "slots": {
                "category": "3C数码",
                "product_name": "手机",
                "price_max": 1000,
            },
        },
    )

    assert captured["slots"]["category"] == "食品"
    assert captured["slots"]["product_name"] == "零食"
    assert captured["category"] == "食品"
    assert captured["price_max"] == 100


async def test_recommend_tool_extracts_food_category_without_llm(monkeypatch):
    from app.services.recommend import strategies

    captured = {}

    async def fake_recommend(req, db=None):
        captured["slots"] = req.slots

        class FakeResult:
            def model_dump(self):
                return {"products": [{"product_id": 2, "name": "办公室下午茶"}]}

        return FakeResult()

    monkeypatch.setattr(strategies, "recommend", fake_recommend)

    result = await tool_registry._recommend_products(
        {"query": "办公室吃的", "limit": 3},
        {
            "db": object(),
            "history": [
                {"role": "user", "content": "我想要推荐商品"},
                {"role": "assistant", "content": "请问您想要什么类型？"},
            ],
        },
    )

    assert result["products"]
    assert captured["slots"]["category"] == "食品"
    assert captured["slots"]["product_name"] is None


async def test_recommend_tool_does_not_treat_generic_category_word_as_product_name(monkeypatch):
    from app.services.recommend import strategies

    captured = {}

    async def fake_recommend(req, db=None):
        captured["slots"] = req.slots

        class FakeResult:
            def model_dump(self):
                return {"products": [{"product_id": 3, "name": "办公室坚果"}]}

        return FakeResult()

    monkeypatch.setattr(strategies, "recommend", fake_recommend)

    await tool_registry._recommend_products(
        {"query": "办公室吃的", "limit": 3},
        {"db": object()},
    )

    assert captured["slots"]["category"] == "食品"
    assert captured["slots"]["product_name"] is None


async def test_recommend_tool_clears_stale_product_name_when_current_category_changes(monkeypatch):
    from app.services.recommend import strategies

    captured = {}

    async def fake_recommend(req, db=None):
        captured["slots"] = req.slots

        class FakeResult:
            def model_dump(self):
                return {"products": [{"product_id": 4, "name": "办公室饼干"}]}

        return FakeResult()

    monkeypatch.setattr(strategies, "recommend", fake_recommend)

    await tool_registry._recommend_products(
        {"query": "食品", "limit": 3},
        {
            "db": object(),
            "slots": {
                "category": "3C数码",
                "product_name": "手机",
            },
        },
    )

    assert captured["slots"]["category"] == "食品"
    assert captured["slots"]["product_name"] is None


async def test_query_order_tool_without_db():
    result = await tool_registry._query_order({"phone": "13800000001"}, {"db": None})
    assert result["error"] == "数据库不可用"
