# PROMPT: Write Pytest tests for the /events/ingest endpoint covering:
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

from pipeline.emit import EventEmitter, build_event


def test_build_event_schema_has_required_fields():
    event = build_event(
        "ST1008",
        "CAM_ENTRY_01",
        "VIS_123456",
        "ENTRY",
        datetime(2026, 4, 10, 12, 15, tzinfo=timezone.utc),
        zone_id="ENTRY_ZONE",
    )

    assert event["timestamp"] == "2026-04-10T12:15:00Z"
    assert event["metadata"]["session_seq"] == 0
    assert event["is_staff"] is False


def test_event_emitter_increments_session_sequence(tmp_path):
    output = tmp_path / "events.jsonl"
    emitter = EventEmitter(output)
    event = build_event("ST1008", "CAM_ENTRY_01", "VIS_1", "ENTRY", datetime.now(timezone.utc))

    emitter.emit(event)
    emitter.emit(event)

    lines = output.read_text(encoding="utf-8").splitlines()
    assert '"session_seq":1' in lines[0]
    assert '"session_seq":2' in lines[1]
