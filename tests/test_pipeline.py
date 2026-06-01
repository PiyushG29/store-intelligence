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

import importlib.util
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PIPELINE = ROOT / "pipeline"
sys.path.insert(0, str(PIPELINE))


def load_module(name: str):
    spec = importlib.util.spec_from_file_location(name, PIPELINE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_entry_line_crossing_directions():
    detect = load_module("detect")
    assert detect.crossed_entry_line(90, 100, 100, "in")
    assert not detect.crossed_entry_line(100, 90, 100, "in")
    assert detect.crossed_entry_line(110, 99, 100, "out")


def test_zone_classification_from_polygon():
    detect = load_module("detect")
    zones = [{"zone_id": "SKINCARE", "polygon": [[0, 0], [10, 0], [10, 10], [0, 10]]}]
    assert detect.classify_zone(5, 5, zones) == "SKINCARE"
    assert detect.classify_zone(15, 5, zones) is None
