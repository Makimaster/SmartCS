from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_personalized_api_returns_semantic_result():
    resp = client.post(
        "/api/recommend/personalized",
        json={
            "conversation_history": [
                {"role": "user", "content": "有没有适合送女朋友的礼物，预算200左右，精致一点"}
            ],
            "limit": 3,
        },
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["strategy"] == "semantic"
    assert len(body["data"]["products"]) == 3


def test_hot_api_returns_products():
    resp = client.get("/api/recommend/hot?category=礼品&limit=2")

    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert len(body["data"]["products"]) == 2
    assert body["data"]["products"][0]["category"] == "礼品"


def test_related_api_returns_products():
    resp = client.get("/api/recommend/related/101?limit=2")

    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert len(body["data"]["products"]) == 2


def test_rebuild_product_embeddings_api(monkeypatch):
    async def fake_rebuild_all(db=None):
        return 7

    from app.api import recommend

    monkeypatch.setattr(recommend.product_embedding, "rebuild_all", fake_rebuild_all)

    resp = client.post("/api/recommend/products/rebuild-embeddings")

    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["rebuilt_count"] == 7


def test_recommend_routes_have_names_and_descriptions():
    schema = client.get("/openapi.json").json()
    personalized = schema["paths"]["/api/recommend/personalized"]["post"]
    hot = schema["paths"]["/api/recommend/hot"]["get"]
    related = schema["paths"]["/api/recommend/related/{product_id}"]["get"]
    rebuild_embeddings = schema["paths"]["/api/recommend/products/rebuild-embeddings"]["post"]

    assert personalized["summary"] == "个性化推荐"
    assert "会话上下文" in personalized["description"]
    assert hot["summary"] == "热门推荐"
    assert "冷启动" in hot["description"]
    assert related["summary"] == "关联推荐"
    assert "类似款" in related["description"]
    assert rebuild_embeddings["summary"] == "重建商品向量"
