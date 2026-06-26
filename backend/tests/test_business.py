"""模块 3 业务接口冒烟测试。

只覆盖无 DB 依赖的路径（如 get_policy）与 404 异常路径，
DB 集成测试由模块 5 的端到端联调阶段统一进行。
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.business import ticket_service

client = TestClient(app)


# ---- 售后政策（纯逻辑，无 DB）----
@pytest.mark.parametrize("policy_type", ["return", "exchange", "refund", "complaint"])
def test_policy_ok(policy_type):
    resp = client.get(f"/api/business/ticket/policy/{policy_type}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["type"] == policy_type
    assert body["data"]["title"]
    assert body["data"]["content"]


def test_policy_unknown_type_returns_404():
    resp = client.get("/api/business/ticket/policy/unknown_type")
    assert resp.status_code == 404
    assert resp.json()["code"] == 40400


# ---- ticket_service.create 入参校验 ----
@pytest.mark.asyncio
async def test_create_ticket_rejects_invalid_type():
    from app.core.exceptions import BizError

    with pytest.raises(BizError):
        # db 不会被用到，因为类型校验在最前面
        await ticket_service.create(db=None, type="bad_type", user_id=1)


@pytest.mark.asyncio
async def test_create_ticket_requires_user_id():
    from app.core.exceptions import BizError

    with pytest.raises(BizError):
        await ticket_service.create(db=None, type="return")
