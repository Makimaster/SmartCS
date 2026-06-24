"""物流服务测试。"""
from app.services.business import logistics_service


async def test_track_found(db):
    result = await logistics_service.track(db, db.seed["order_id"])
    assert result is not None
    assert result["carrier"] == "顺丰速运"
    assert result["tracking_no"] == "SF123456789012"
    assert len(result["tracks"]) >= 1


async def test_track_missing(db):
    assert await logistics_service.track(db, 99999) is None
