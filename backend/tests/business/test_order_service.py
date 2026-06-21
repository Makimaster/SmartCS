"""订单服务测试。"""
from app.services.business import order_service


async def test_query_by_phone_found(db):
    orders = await order_service.query_by_phone(db, "13800000001")
    assert len(orders) == 1
    assert orders[0]["status"] == "已发货"
    assert orders[0]["total_amount"] == 198.0


async def test_query_by_phone_not_found(db):
    assert await order_service.query_by_phone(db, "13900000000") == []


async def test_get_detail_with_items(db):
    detail = await order_service.get_detail(db, db.seed["order_id"])
    assert detail is not None
    assert len(detail["items"]) == 2
    names = {item["name"] for item in detail["items"]}
    assert "透明防摔手机壳" in names


async def test_get_detail_missing(db):
    assert await order_service.get_detail(db, 99999) is None
