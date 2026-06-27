from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_personalized_api_returns_semantic_empty_without_db():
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
    assert body["data"]["products"] == []
    assert body["data"]["need_tags"]["gift_for"] == "女朋友"


def test_hot_api_returns_empty_without_db():
    resp = client.get("/api/recommend/hot?category=礼品&limit=2")

    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["products"] == []


def test_related_api_returns_empty_without_db():
    resp = client.get("/api/recommend/related/101?limit=2")

    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["products"] == []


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


def test_sync_product_embedding_api(monkeypatch):
    async def fake_sync_product(product_id, db=None):
        return product_id == 101

    from app.api import recommend

    monkeypatch.setattr(recommend.product_embedding, "sync_product", fake_sync_product)

    resp = client.post("/api/recommend/products/101/sync-embedding")

    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"] == {"product_id": 101, "synced": True}


def test_delete_product_embedding_api(monkeypatch):
    async def fake_delete_product(product_id):
        return product_id == 101

    from app.api import recommend

    monkeypatch.setattr(recommend.product_embedding, "delete_product", fake_delete_product)

    resp = client.delete("/api/recommend/products/101/embedding")

    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"] == {"product_id": 101, "deleted": True}


def test_recommend_event_api_accepts_exposure_event():
    resp = client.post(
        "/api/recommend/events",
        json={
            "event_type": "exposure",
            "request_id": "rec_test_001",
            "session_id": "s_test_001",
            "user_id": "u_test_001",
            "product_id": 101,
            "strategy": "semantic",
            "position": 1,
        },
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["accepted"] is True
    assert body["data"]["event_id"].startswith("reve_")


def test_recommend_event_api_rejects_unknown_event_type():
    resp = client.post(
        "/api/recommend/events",
        json={
            "event_type": "unknown",
            "request_id": "rec_test_001",
            "session_id": "s_test_001",
            "product_id": 101,
            "strategy": "semantic",
            "position": 1,
        },
    )

    assert resp.status_code == 422


def test_recommend_event_stats_api_returns_counts(monkeypatch):
    from app.api import recommend

    async def fake_get_event_stats(db=None, hours=24):
        return {
            "hours": hours,
            "total": 13,
            "by_type": {"exposure": 10, "click": 3},
            "ctr": 0.3,
            "purchase_rate": 0.0,
        }

    monkeypatch.setattr(recommend.event_service, "get_event_stats", fake_get_event_stats)

    resp = client.get("/api/recommend/events/stats?hours=6")

    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["hours"] == 6
    assert body["data"]["total"] == 13
    assert body["data"]["by_type"]["click"] == 3
    assert body["data"]["ctr"] == 0.3


def test_user_profile_api_returns_feedback_profile(monkeypatch):
    from app.api import recommend

    async def fake_get_user_profile(db=None, user_id=None, limit=20):
        return {
            "user_id": user_id,
            "preferred_categories": ["食品", "3C数码"],
            "recent_product_ids": [101, 201],
            "price_min": 99.0,
            "price_max": 399.0,
        }

    monkeypatch.setattr(recommend.user_profile, "get_user_profile", fake_get_user_profile)

    resp = client.get("/api/recommend/users/u_001/profile?limit=5")

    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["user_id"] == "u_001"
    assert body["data"]["preferred_categories"] == ["食品", "3C数码"]


def test_recommend_routes_have_names_and_descriptions():
    schema = client.get("/openapi.json").json()
    personalized = schema["paths"]["/api/recommend/personalized"]["post"]
    hot = schema["paths"]["/api/recommend/hot"]["get"]
    related = schema["paths"]["/api/recommend/related/{product_id}"]["get"]
    rebuild_embeddings = schema["paths"]["/api/recommend/products/rebuild-embeddings"]["post"]
    events = schema["paths"]["/api/recommend/events"]["post"]
    event_stats = schema["paths"]["/api/recommend/events/stats"]["get"]
    user_profile = schema["paths"]["/api/recommend/users/{user_id}/profile"]["get"]

    assert personalized["summary"] == "个性化推荐"
    assert "会话上下文" in personalized["description"]
    assert hot["summary"] == "热门推荐"
    assert "冷启动" in hot["description"]
    assert related["summary"] == "关联推荐"
    assert "类似款" in related["description"]
    assert rebuild_embeddings["summary"] == "重建商品向量"
    assert events["summary"] == "推荐反馈事件"
    assert "曝光" in events["description"]
    assert event_stats["summary"] == "推荐反馈统计"
    assert "点击" in event_stats["description"]
    assert user_profile["summary"] == "推荐用户画像"
    assert "反馈事件" in user_profile["description"]
