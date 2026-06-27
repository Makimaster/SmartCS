from app.services.recommend.taxonomy import (
    categories_match,
    category_family,
    db_category,
    normalize_category,
)


def test_db_category_maps_aliases_and_ignores_virtual_categories():
    assert db_category("食品零食") == "食品"
    assert db_category("零食") == "食品"
    assert db_category("3C") == "3C数码"
    assert db_category("礼品") == ""


def test_normalize_category_keeps_external_aliases_consistent():
    assert normalize_category("食品零食") == "食品"
    assert normalize_category(" 3C ") == "3C数码"
    assert normalize_category(None) is None


def test_categories_match_uses_shared_category_family():
    assert categories_match("食品零食", "食品") is True
    assert categories_match("数码", "3C数码") is True
    assert categories_match("食品", "3C数码") is False
    assert category_family("零食") == {"食品", "食品零食", "零食"}
