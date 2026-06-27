"""系统配置接口测试。"""
from fastapi.testclient import TestClient

from app.main import app


def test_get_and_update_settings():
    client = TestClient(app)

    get_resp = client.get("/api/settings")
    assert get_resp.status_code == 200
    assert get_resp.json()["data"]["temperature"] == 0.7

    update_resp = client.put(
        "/api/settings",
        json={
            "temperature": 0.5,
            "top_p": 0.85,
            "max_tokens": 1024,
            "escalate_threshold": 3,
            "recommend_count": 8,
        },
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["data"]["recommend_count"] == 8

    get_again = client.get("/api/settings")
    assert get_again.json()["data"]["temperature"] == 0.5
