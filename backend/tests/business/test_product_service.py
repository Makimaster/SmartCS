"""商品服务测试。"""
from app.services.business import product_service


async def test_search_all(db):
    result = await product_service.search(db)
    assert result["total"] == 2
    assert len(result["items"]) == 2


async def test_search_by_keyword(db):
    result = await product_service.search(db, keyword="手机壳")
    assert result["total"] == 1
    assert result["items"][0]["name"] == "透明防摔手机壳"


async def test_search_by_category_and_price(db):
    result = await product_service.search(db, category="礼品", min_price=100)
    assert result["total"] == 1
    assert result["items"][0]["name"] == "星黛露毛绒公仔"


async def test_get_detail(db):
    detail = await product_service.get_detail(db, db.seed["p1"])
    assert detail["name"] == "透明防摔手机壳"
    assert detail["price"] == 39.0


async def test_get_detail_missing(db):
    assert await product_service.get_detail(db, 99999) is None
