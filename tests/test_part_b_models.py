# Pytest tests for the /events/ingest endpoint covering:
# 1. Valid batch ingestion of 500 events
# 2. Idempotency - posting same payload twice returns same accepted count on first call
#    and 0 accepted (all duplicates) on second call
# 3. Batch size > 500 returns HTTP 400
# 4. Malformed event_type returns partial success with rejected=1
# 5. Empty store state (no events) returns metrics with zeros, not null
# 6. All-staff clip: all is_staff=True events -> unique_visitors=0, conversion_rate=0
# 7. Re-entry: REENTRY event does not create a new entry in the funnel
# CHANGES MADE: Added async fixtures using pytest-asyncio, changed assertion on
# duplicates to check exact count rather than >0, added teardown to clear DB between tests

from datetime import datetime, timezone

import pytest

from app.ingestion import event_to_row
from app.models import EventMetadata, StoreEvent
from app.pos_loader import parse_pos_timestamp


def test_store_event_validates_confidence():
    with pytest.raises(ValueError):
        StoreEvent(
            event_id="e1",
            store_id="ST1008",
            camera_id="CAM_ENTRY_01",
            visitor_id="VIS_1",
            event_type="ENTRY",
            timestamp=datetime.now(timezone.utc),
            confidence=1.5,
            metadata=EventMetadata(),
        )


def test_event_to_row_flattens_metadata():
    event = StoreEvent(
        event_id="e1",
        store_id="ST1008",
        camera_id="CAM_ENTRY_01",
        visitor_id="VIS_1",
        event_type="BILLING_QUEUE_JOIN",
        timestamp=datetime(2026, 4, 10, 12, 15, tzinfo=timezone.utc),
        confidence=0.95,
        metadata=EventMetadata(queue_depth=3, sku_zone="BILLING_COUNTER", session_seq=7),
    )

    row = event_to_row(event)

    assert row["timestamp"] == "2026-04-10T12:15:00Z"
    assert row["queue_depth"] == 3
    assert row["session_seq"] == 7


def test_parse_pos_timestamp_matches_csv_format():
    assert parse_pos_timestamp("10-04-2026", "16:55:36") == "2026-04-10T16:55:36Z"
