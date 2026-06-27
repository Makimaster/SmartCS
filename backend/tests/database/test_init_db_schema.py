from pathlib import Path
import importlib.util


PROJECT_ROOT = Path(__file__).resolve().parents[3]


def _load_seed_data():
    path = PROJECT_ROOT.joinpath("scripts", "seed_data.py")
    spec = importlib.util.spec_from_file_location("seed_data", path)
    seed_data = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(seed_data)
    return seed_data


def test_init_db_migrates_existing_shipments_tracks_column():
    sql = PROJECT_ROOT.joinpath("scripts", "init_db.sql").read_text(
        encoding="utf-8"
    )

    assert "ALTER TABLE shipments" in sql
    assert "ADD COLUMN IF NOT EXISTS tracks" in sql


def test_init_db_creates_recommend_events_table():
    sql = PROJECT_ROOT.joinpath("scripts", "init_db.sql").read_text(
        encoding="utf-8"
    )

    assert "CREATE TABLE IF NOT EXISTS recommend_events" in sql
    assert "request_id" in sql
    assert "event_type" in sql
    assert "idx_recommend_events_request" in sql
    assert "uq_recommend_exposure_identity" in sql
    assert "uq_recommend_action_identity" in sql
    assert "position" in sql


def test_seed_data_completion_message_is_windows_console_safe():
    script = PROJECT_ROOT.joinpath("scripts", "seed_data.py").read_text(
        encoding="utf-8"
    )

    assert "Mock 数据生成完成。".encode("gbk")
    assert "✅" not in script


def test_seed_product_record_keeps_name_and_description_consistent():
    seed_data = _load_seed_data()

    for category in seed_data.CATEGORIES:
        record = seed_data._gen_product_record(category)

        assert record["name"].startswith(f"{record['brand']} ")
        assert record["product"] in record["name"]
        assert f"【品牌】{record['brand']}" in record["description"]
        assert record["product"] in record["description"]


def test_seed_data_has_tiered_catalog_and_real_order_item_prices():
    path = PROJECT_ROOT.joinpath("scripts", "seed_data.py")
    seed_data = _load_seed_data()

    assert hasattr(seed_data, "PRICE_TIERS")
    assert {"budget", "standard", "premium", "luxury"} <= set(seed_data.PRICE_TIERS)

    rows = seed_data._build_product_catalog()
    assert len(rows) >= 700

    phone_rows = [
        row for row in rows
        if row["category"] == "3C数码" and row["product"] == "智能手机"
    ]
    assert len({row["brand"] for row in phone_rows}) >= 8
    assert {row["tier"] for row in phone_rows} >= {"budget", "standard", "premium", "luxury"}
    assert min(row["price"] for row in phone_rows) < 1000
    assert max(row["price"] for row in phone_rows) > 8000

    script = path.read_text(encoding="utf-8")
    assert "product_prices[pid]" in script
    assert "random.uniform(9.9, 999)" not in script


def test_seed_data_rebuilds_product_embeddings_after_bulk_import(monkeypatch):
    seed_data = _load_seed_data()
    called = {"rebuilt": False}

    class FakeCursor:
        def execute(self, sql, params=None):
            self.sql = sql

        def fetchone(self):
            return [1]

        def fetchall(self):
            return []

        def close(self):
            pass

    class FakeConnection:
        autocommit = False

        def cursor(self):
            return FakeCursor()

        def close(self):
            pass

    def fake_connect(dsn):
        return FakeConnection()

    def fake_rebuild_product_embeddings():
        called["rebuilt"] = True

    monkeypatch.setattr(seed_data.psycopg2, "connect", fake_connect)
    monkeypatch.setattr(
        seed_data,
        "_build_product_catalog",
        lambda: [
            {
                "name": "测试商品",
                "category": "食品",
                "price": 19.9,
                "description": "用于测试批量导入后的向量同步",
            }
        ],
    )
    monkeypatch.setattr(seed_data, "_rebuild_product_embeddings", fake_rebuild_product_embeddings)

    seed_data.seed()

    assert called["rebuilt"] is True
