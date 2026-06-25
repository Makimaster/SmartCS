from pathlib import Path


def test_init_db_migrates_existing_shipments_tracks_column():
    sql = Path(__file__).resolve().parents[2].joinpath("scripts", "init_db.sql").read_text(
        encoding="utf-8"
    )

    assert "ALTER TABLE shipments" in sql
    assert "ADD COLUMN IF NOT EXISTS tracks" in sql


def test_seed_data_completion_message_is_windows_console_safe():
    script = Path(__file__).resolve().parents[2].joinpath("scripts", "seed_data.py").read_text(
        encoding="utf-8"
    )

    assert "Mock 数据生成完成。".encode("gbk")
    assert "✅" not in script
