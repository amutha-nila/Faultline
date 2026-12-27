from contextlib import contextmanager
from types import SimpleNamespace

import pandas as pd

import faultline.live_sources as live_sources
from faultline.db import init_db, add_telemetry, connect


class FakeResponse:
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
            "feeds": [{
                "created_at": "2026-01-01T00:00:00Z",
                "entry_id": 1,
                "field1": "21",
                "field2": "1.2",
                "field3": "3",
                "field4": "1200",
            }],
        }


@contextmanager
def no_existing_rows():
    class Con:
        def execute(self, *args, **kwargs):
            return SimpleNamespace(fetchone=lambda: None)
    yield Con()


def test_mocked_thingspeak_ingestion(monkeypatch):
    monkeypatch.setattr(live_sources.requests, "get", lambda *a, **k: FakeResponse())
    monkeypatch.setattr(live_sources, "connect", no_existing_rows)
    inserted = []
    monkeypatch.setattr(live_sources, "add_telemetry", lambda **kw: inserted.append(kw))
    monkeypatch.setattr(live_sources, "log_ingestion", lambda **kw: None)
    result = live_sources.fetch_thingspeak("123")
    assert result["received"] == 1
    assert len(inserted) == 1


def test_telemetry_duplicate_prevention():
    init_db()
    source = "test:duplicate-prevention"
    timestamp = "2026-12-27T12:00:00Z"
    add_telemetry(timestamp, source, 1)
    add_telemetry(timestamp, source, 1)
    with connect() as con:
        count = con.execute(
            "SELECT COUNT(*) FROM telemetry WHERE source = ? AND observed_at = ?",
            (source, timestamp),
        ).fetchone()[0]
    assert count == 1
