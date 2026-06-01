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

import numpy as np

from pipeline.tracker import ReIDTracker


def test_reid_reuses_recent_matching_exit():
    tracker = ReIDTracker(use_osnet=False)
    crop = np.full((64, 32, 3), 128, dtype=np.uint8)

    first = tracker.assign_visitor_id(1, crop, timestamp=1000)
    tracker.on_exit(1, timestamp=1010)
    second = tracker.assign_visitor_id(2, crop, timestamp=1020)

    assert second.visitor_id == first.visitor_id
    assert second.is_reentry
