from pathlib import Path
import importlib.util


PROJECT_ROOT = Path(__file__).resolve().parents[3]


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
    assert "uq_recommend_events_identity" in sql


def test_seed_data_completion_message_is_windows_console_safe():
    script = PROJECT_ROOT.joinpath("scripts", "seed_data.py").read_text(
        encoding="utf-8"
    )

    assert "Mock 数据生成完成。".encode("gbk")
    assert "✅" not in script


def test_seed_product_record_keeps_name_and_description_consistent():
    path = PROJECT_ROOT.joinpath("scripts", "seed_data.py")
    spec = importlib.util.spec_from_file_location("seed_data", path)
    seed_data = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(seed_data)

    for category in seed_data.CATEGORIES:
        record = seed_data._gen_product_record(category)

        assert record["name"].startswith(f"{record['brand']} ")
        assert record["product"] in record["name"]
        assert f"【品牌】{record['brand']}" in record["description"]
        assert record["product"] in record["description"]


def test_seed_data_has_tiered_catalog_and_real_order_item_prices():
    path = PROJECT_ROOT.joinpath("scripts", "seed_data.py")
    spec = importlib.util.spec_from_file_location("seed_data", path)
    seed_data = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(seed_data)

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
