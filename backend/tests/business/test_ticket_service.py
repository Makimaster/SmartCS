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


async def test_create_invalid_type_rejected(db):
    from app.core.exceptions import BizError

    try:
        await ticket_service.create(
            db, user_id=db.seed["user_id"], type="不存在的类型", description="x",
        )
    except BizError:
        return
    raise AssertionError("非法售后类型应被拒绝")


async def test_update_status(db):
    ticket_id = await ticket_service.create(
        db, user_id=db.seed["user_id"], type="refund", description="申请退款",
    )

    updated = await ticket_service.update_status(db, ticket_id, "processing")
    assert updated is not None
    assert updated["status"] == "processing"

    progress = await ticket_service.get_progress(db, ticket_id)
    assert progress["status"] == "processing"


async def test_list_completed_status_includes_legacy_done(db):
    ticket_id = await ticket_service.create(
        db, user_id=db.seed["user_id"], type="return", description="已处理",
    )
    await ticket_service.update_status(db, ticket_id, "done")

    result = await ticket_service.list_tickets(db, status="completed")

    assert result["total"] == 1
    assert result["items"][0]["status"] == "completed"


async def test_update_missing_status(db):
    assert await ticket_service.update_status(db, 99999, "processing") is None


async def test_get_missing(db):
    assert await ticket_service.get_progress(db, 99999) is None


async def test_get_policy():
    policy = await ticket_service.get_policy("return")
    assert policy["type"] == "return"
    assert "退货" in policy["title"]
    from app.core.exceptions import NotFoundError

    try:
        await ticket_service.get_policy("xxx")
    except NotFoundError:
        return
    raise AssertionError("未知政策类型应返回 NotFoundError")
