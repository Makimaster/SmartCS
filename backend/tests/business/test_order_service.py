"""订单服务测试。"""
from app.services.business import order_service, product_service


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


async def test_create_product_syncs_embedding(db, monkeypatch):
    synced_ids = []

    async def fake_sync_product(product_id, db=None):
        synced_ids.append(product_id)
        return True

    monkeypatch.setattr(product_service.product_embedding, "sync_product", fake_sync_product)

    product = await product_service.create(
        db,
        {
            "name": "新增测试零食",
            "category": "食品",
            "price": 19.9,
            "stock": 100,
            "sales_count": 0,
            "description": "办公室下午茶",
            "image_url": "",
        },
    )

    assert product["product_id"] in synced_ids
    assert product["name"] == "新增测试零食"


async def test_update_product_syncs_embedding(db, monkeypatch):
    synced_ids = []

    async def fake_sync_product(product_id, db=None):
        synced_ids.append(product_id)
        return True

    monkeypatch.setattr(product_service.product_embedding, "sync_product", fake_sync_product)

    updated = await product_service.update(
        db,
        db.seed["p1"],
        {"name": "升级版透明防摔手机壳", "stock": 88},
    )

    assert updated is not None
    assert updated["name"] == "升级版透明防摔手机壳"
    assert synced_ids == [db.seed["p1"]]


async def test_delete_product_embedding_removes_vector(db, monkeypatch):
    deleted_ids = []

    async def fake_delete_product(product_id):
        deleted_ids.append(product_id)
        return True

    monkeypatch.setattr(product_service.product_embedding, "delete_product", fake_delete_product)

    deleted = await product_service.delete_embedding(db.seed["p1"])

    assert deleted is True
    assert deleted_ids == [db.seed["p1"]]
