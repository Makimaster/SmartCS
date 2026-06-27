from app.services.recommend import user_profile


class FakeRows:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class FakeDB:
    def __init__(self, rows):
        self.rows = rows
        self.statements = []

    async def execute(self, statement):
        self.statements.append(statement)
        return FakeRows(self.rows)


async def test_get_user_profile_uses_recent_feedback_products():
    db = FakeDB([
        (101, "食品", 99.0),
        (102, "食品", 129.0),
        (201, "3C数码", 399.0),
    ])

    profile = await user_profile.get_user_profile(db, user_id="u_001")

    assert profile == {
        "user_id": "u_001",
        "preferred_categories": ["食品", "3C数码"],
        "recent_product_ids": [101, 102, 201],
        "price_min": 99.0,
        "price_max": 399.0,
    }
    assert db.statements


async def test_get_user_profile_deduplicates_recent_products():
    db = FakeDB([
        (101, "食品", 99.0),
        (101, "食品", 99.0),
        (201, "3C数码", 399.0),
    ])

    profile = await user_profile.get_user_profile(db, user_id="u_001")

    assert profile["recent_product_ids"] == [101, 201]


async def test_get_user_profile_prefers_frequent_categories_over_latest_single_event():
    db = FakeDB([
        (301, "美妆", 199.0),
        (101, "食品", 99.0),
        (102, "食品", 129.0),
        (201, "3C数码", 399.0),
    ])

    profile = await user_profile.get_user_profile(db, user_id="u_001")

    assert profile["preferred_categories"] == ["食品", "美妆", "3C数码"]


async def test_get_user_profile_handles_missing_db_or_user():
    assert await user_profile.get_user_profile(None, user_id="u_001") == {
        "user_id": "u_001",
        "preferred_categories": [],
        "recent_product_ids": [],
        "price_min": None,
        "price_max": None,
    }
    assert await user_profile.get_user_profile(FakeDB([]), user_id=None) == {
        "user_id": None,
        "preferred_categories": [],
        "recent_product_ids": [],
        "price_min": None,
        "price_max": None,
    }
