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

from pipeline.staff_classifier import StaffClassifier


def test_staff_uniform_hue_detection_for_blue_upper_body():
    classifier = StaffClassifier(uniform_hue_range=(100, 130), min_uniform_ratio=0.2)
    crop = np.zeros((100, 50, 3), dtype=np.uint8)
    crop[:45, :] = [128, 0, 0]

    is_staff, confidence = classifier.is_staff(crop)

    assert is_staff
    assert confidence >= 0.2
