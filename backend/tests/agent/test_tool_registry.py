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
    """推荐工具基于 Mock 商品池，无需数据库即可返回结果。"""
    result = await tool_registry._recommend_products(
        {"query": "送女朋友的礼物 预算200"}, {"db": None}
    )
    assert "products" in result
    assert len(result["products"]) > 0


async def test_query_order_tool_without_db():
    result = await tool_registry._query_order({"phone": "13800000001"}, {"db": None})
    assert result["error"] == "数据库不可用"
