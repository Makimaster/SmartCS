"""售后工单服务测试。"""
from app.services.business import ticket_service


async def test_create_and_get(db):
    ticket_id = await ticket_service.create(
        db, user_id=db.seed["user_id"], type="return",
        description="尺码不合适", order_id=db.seed["order_id"],
    )
    assert ticket_id is not None

    progress = await ticket_service.get_progress(db, ticket_id)
    assert progress["type"] == "return"
    assert progress["status"] == "pending"


async def test_create_invalid_type_falls_back(db):
    ticket_id = await ticket_service.create(
        db, user_id=db.seed["user_id"], type="不存在的类型", description="x",
    )
    progress = await ticket_service.get_progress(db, ticket_id)
    assert progress["type"] == "complaint"


async def test_get_missing(db):
    assert await ticket_service.get_progress(db, 99999) is None


async def test_get_policy():
    policy = await ticket_service.get_policy("return")
    assert "退货" in policy["title"]
    unknown = await ticket_service.get_policy("xxx")
    assert unknown["title"] == "未知政策"
