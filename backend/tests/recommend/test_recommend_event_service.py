from app.schemas.recommend import RecommendEventRequest
from app.services.recommend import event_service


class FakeDB:
    def __init__(self, existing=None, position_matches=True):
        self.added = []
        self.committed = False
        self.refreshed = []
        self.existing = existing
        self.position_matches = position_matches
        self.statements = []

    def add(self, item):
        self.added.append(item)

    async def execute(self, statement):
        self.statements.append(statement)
        if "recommend_events.position =" in str(statement) and not self.position_matches:
            return FakeExistingResult(None)
        return FakeExistingResult(self.existing)

    async def commit(self):
        self.committed = True

    async def refresh(self, item):
        item.id = 123
        self.refreshed.append(item)


class FakeExistingResult:
    def __init__(self, existing):
        self.existing = existing

    def scalar_one_or_none(self):
        return self.existing


async def test_record_event_persists_when_db_available():
    db = FakeDB()
    req = RecommendEventRequest(
        event_type="click",
        request_id="rec_test_001",
        session_id="s_test_001",
        user_id="u_test_001",
        product_id=101,
        strategy="semantic",
        position=1,
    )

    result = await event_service.record_event(db, req)

    assert result.accepted is True
    assert result.event_id == "reve_123"
    assert db.committed is True
    assert len(db.added) == 1
    event = db.added[0]
    assert event.event_type == "click"
    assert event.request_id == "rec_test_001"
    assert event.product_id == 101


async def test_record_event_is_idempotent_for_duplicate_event():
    existing = type("ExistingEvent", (), {"id": 456})()
    db = FakeDB(existing=existing)
    req = RecommendEventRequest(
        event_type="exposure",
        request_id="rec_test_001",
        session_id="s_test_001",
        user_id="u_test_001",
        product_id=101,
        strategy="semantic",
        position=1,
    )

    result = await event_service.record_event(db, req)

    assert result.accepted is True
    assert result.event_id == "reve_456"
    assert db.added == []
    assert db.committed is False
    assert db.statements


async def test_record_event_keeps_exposures_for_different_positions():
    existing = type("ExistingEvent", (), {"id": 456, "position": 1})()
    db = FakeDB(existing=existing, position_matches=False)
    req = RecommendEventRequest(
        event_type="exposure",
        request_id="rec_test_001",
        session_id="s_test_001",
        user_id="u_test_001",
        product_id=101,
        strategy="semantic",
        position=2,
    )

    await event_service.record_event(db, req)

    assert len(db.added) == 1


async def test_record_event_keeps_clicks_idempotent_across_positions():
    existing = type("ExistingEvent", (), {"id": 456, "position": 1})()
    db = FakeDB(existing=existing, position_matches=False)
    req = RecommendEventRequest(
        event_type="click",
        request_id="rec_test_001",
        session_id="s_test_001",
        user_id="u_test_001",
        product_id=101,
        strategy="semantic",
        position=2,
    )

    result = await event_service.record_event(db, req)

    assert result.event_id == "reve_456"
    assert db.added == []


async def test_record_event_accepts_without_db():
    req = RecommendEventRequest(
        event_type="exposure",
        request_id="rec_test_002",
        product_id=102,
        strategy="popular",
        position=2,
    )

    result = await event_service.record_event(None, req)

    assert result.accepted is True
    assert result.event_id.startswith("reve_")


class FakeRows:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class FakeStatsDB:
    def __init__(self, rows):
        self.rows = rows
        self.statements = []

    async def execute(self, statement):
        self.statements.append(statement)
        return FakeRows(self.rows)


async def test_get_event_stats_groups_recent_events_by_type():
    db = FakeStatsDB([
        ("exposure", 10),
        ("click", 3),
        ("purchase", 1),
    ])

    stats = await event_service.get_event_stats(db, hours=12)

    assert stats["hours"] == 12
    assert stats["total"] == 14
    assert stats["by_type"] == {
        "exposure": 10,
        "click": 3,
        "purchase": 1,
    }
    assert stats["ctr"] == 0.3
    assert stats["purchase_rate"] == 0.1
    assert db.statements


async def test_get_event_stats_handles_missing_db():
    stats = await event_service.get_event_stats(None, hours=24)

    assert stats == {"hours": 24, "total": 0, "by_type": {}, "ctr": 0.0, "purchase_rate": 0.0}
