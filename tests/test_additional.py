
from uuid import uuid4

import pytest

import faultline.live_sources as live_sources
from faultline.db import init_db, add_telemetry, connect


class FakeResponse:
    def __init__(self, feeds=None):
        self.feeds = feeds if feeds is not None else [{
            "created_at": "2026-01-01T00:00:00Z",
            "entry_id": 1,
            "field1": "21",
            "field2": "1.2",
            "field3": "3",
            "field4": "1200",
        }]

    def raise_for_status(self):
        return None

    def json(self):
        return {
            "channel": {
                "id": 123,
                "field1": "Temperature",
                "field2": "Vibration",
                "field3": "Current",
                "field4": "RPM",
            },
            "feeds": self.feeds,
        }


def test_mocked_thingspeak_ingestion(monkeypatch):
    monkeypatch.setattr(
        live_sources.requests,
        "get",
        lambda *a, **k: FakeResponse()
    )

    inserted_records = []

    def fake_add_telemetry(**kwargs):
        inserted_records.append(kwargs)
        return True

    monkeypatch.setattr(live_sources, "add_telemetry", fake_add_telemetry)
    monkeypatch.setattr(live_sources, "log_ingestion", lambda **kwargs: None)

    result = live_sources.fetch_thingspeak("123")

    assert result["received"] == 1
    assert result["inserted"] == 1
    assert len(inserted_records) == 1


def test_thingspeak_inserted_count_uses_actual_insertions(monkeypatch):
    feeds = [
        {
            "created_at": "2026-01-01T00:00:00Z",
            "entry_id": 1,
            "field1": "21",
            "field2": "1.2",
            "field3": "3",
            "field4": "1200",
        },
        {
            "created_at": "2026-01-01T00:01:00Z",
            "entry_id": 2,
            "field1": "22",
            "field2": "1.3",
            "field3": "3.2",
            "field4": "1250",
        },
    ]

    monkeypatch.setattr(
        live_sources.requests,
        "get",
        lambda *a, **k: FakeResponse(feeds)
    )

    insertion_results = iter([True, False])
    monkeypatch.setattr(
        live_sources,
        "add_telemetry",
        lambda **kwargs: next(insertion_results)
    )

    logged = {}
    monkeypatch.setattr(
        live_sources,
        "log_ingestion",
        lambda **kwargs: logged.update(kwargs)
    )

    result = live_sources.fetch_thingspeak("123")

    assert result["received"] == 2
    assert result["inserted"] == 1
    assert logged["received"] == 2
    assert logged["inserted"] == 1


def test_telemetry_duplicate_prevention():
    init_db()

    source = f"test:duplicate-prevention:{uuid4().hex}"
    timestamp = f"test-{uuid4().hex}"

    first_insert = add_telemetry(timestamp, source, 1)
    second_insert = add_telemetry(timestamp, source, 1)

    with connect() as con:
        count = con.execute(
            """
            SELECT COUNT(*)
            FROM telemetry
            WHERE source = ? AND observed_at = ?
            """,
            (source, timestamp),
        ).fetchone()[0]

    assert first_insert is True
    assert second_insert is False
    assert count == 1


def test_invalid_channel_is_logged(monkeypatch):
    logged = {}
    monkeypatch.setattr(
        live_sources,
        "log_ingestion",
        lambda **kwargs: logged.update(kwargs)
    )

    with pytest.raises(ValueError, match="Invalid ThingSpeak channel ID"):
        live_sources.fetch_thingspeak("abc")

    assert logged["status"] == "failed"
    assert logged["received"] == 0
    assert logged["inserted"] == 0


def test_thingspeak_http_failure_is_logged_and_reraised(monkeypatch):
    logged = {}

    def failing_request(*args, **kwargs):
        raise live_sources.requests.Timeout("Connection timed out")

    monkeypatch.setattr(live_sources.requests, "get", failing_request)
    monkeypatch.setattr(
        live_sources,
        "log_ingestion",
        lambda **kwargs: logged.update(kwargs)
    )

    with pytest.raises(live_sources.requests.Timeout):
        live_sources.fetch_thingspeak("123")

    assert logged["status"] == "failed"
    assert "timed out" in logged["message"].lower()


def test_numeric_rejects_non_finite_values():
    assert live_sources._numeric("NaN") is None
    assert live_sources._numeric("inf") is None
    assert live_sources._numeric("-inf") is None
    assert live_sources._numeric("25.5") == 25.5


def test_malformed_feeds_are_skipped_and_logged(monkeypatch):
    class MalformedResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "channel": {"id": 123, "field1": "Temperature"},
                "feeds": [
                    {
                        "created_at": "2026-01-01T00:00:00Z",
                        "entry_id": 1,
                        "field1": "25",
                    },
                    None,
                    {"entry_id": 3, "field1": "26"},
                ],
            }

    monkeypatch.setattr(
        live_sources.requests,
        "get",
        lambda *args, **kwargs: MalformedResponse()
    )

    inserted_records = []

    def fake_add_telemetry(**kwargs):
        inserted_records.append(kwargs)
        return True

    monkeypatch.setattr(live_sources, "add_telemetry", fake_add_telemetry)

    logged = {}
    monkeypatch.setattr(
        live_sources,
        "log_ingestion",
        lambda **kwargs: logged.update(kwargs)
    )

    result = live_sources.fetch_thingspeak("123")

    assert result["received"] == 3
    assert result["inserted"] == 1
    assert len(inserted_records) == 1
    assert logged["status"] == "partial"
    assert logged["received"] == 3
    assert logged["inserted"] == 1
    assert "2 rejected" in logged["message"]
def test_thingspeak_mid_batch_database_failure_preserves_counts(
    monkeypatch,
):
    init_db()

    feeds = [
        {
            "created_at": "2026-01-01T10:00:00Z",
            "entry_id": 101,
            "field1": "25",
        },
        {
            "created_at": "2026-01-01T10:01:00Z",
            "entry_id": 102,
            "field1": "26",
        },
        {
            "created_at": "2026-01-01T10:02:00Z",
            "entry_id": 103,
            "field1": "27",
        },
    ]

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "channel": {"field1": "Temperature"},
                "feeds": feeds,
            }

    monkeypatch.setattr(
        live_sources.requests,
        "get",
        lambda *args, **kwargs: FakeResponse(),
    )

    calls = {"count": 0}

    def failing_insert(**kwargs):
        calls["count"] += 1

        if calls["count"] == 1:
            return True

        raise RuntimeError("Simulated database failure")

    monkeypatch.setattr(
        live_sources,
        "add_telemetry",
        failing_insert,
    )

    channel_id = str(uuid4().int % 1000000000 + 1)

    with pytest.raises(
        RuntimeError,
        match="Simulated database failure",
    ):
        live_sources.fetch_thingspeak(channel_id)

    with connect() as con:
        row = con.execute(
            """
            SELECT records_received, records_inserted, status
            FROM ingestion_runs
            WHERE source = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (f"thingspeak:{channel_id}",),
        ).fetchone()

    assert row is not None
    assert row["records_received"] == 3
    assert row["records_inserted"] == 1
    assert row["status"] == "failed"
