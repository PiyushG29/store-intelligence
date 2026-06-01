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
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.sql import text

from app.db import AsyncSessionLocal, init_db
from app.main import app


def make_test_event(
    event_type: str = "ENTRY",
    visitor_id: str | None = None,
    event_id: str | None = None,
    store_id: str = "ST1008",
    zone_id: str | None = "ENTRY_ZONE",
    is_staff: bool = False,
    queue_depth: int | None = None,
) -> dict:
    return {
        "event_id": event_id or f"evt_{uuid4().hex}",
        "store_id": store_id,
        "camera_id": "CAM_ENTRY_01",
        "visitor_id": visitor_id or f"VIS_{uuid4().hex[:8]}",
        "event_type": event_type,
        "timestamp": datetime(2026, 4, 10, 12, 15, tzinfo=timezone.utc).isoformat(),
        "zone_id": zone_id,
        "dwell_ms": 0,
        "is_staff": is_staff,
        "confidence": 0.93,
        "metadata": {
            "queue_depth": queue_depth,
            "sku_zone": zone_id,
            "session_seq": 1,
        },
    }


@pytest_asyncio.fixture(autouse=True)
async def clean_db():
    await init_db()
    async with AsyncSessionLocal() as session:
        await session.execute(text("DELETE FROM events"))
        await session.commit()
    yield
    async with AsyncSessionLocal() as session:
        await session.execute(text("DELETE FROM events"))
        await session.commit()


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client


@pytest.mark.asyncio
async def test_valid_batch_ingestion_of_500_events(client):
    events = [make_test_event() for _ in range(500)]

    response = await client.post("/events/ingest", json={"events": events})

    assert response.status_code == 200
    assert response.json()["accepted"] == 500
    assert response.json()["rejected"] == 0


@pytest.mark.asyncio
async def test_ingest_idempotency(client):
    events = [make_test_event() for _ in range(5)]

    first = await client.post("/events/ingest", json={"events": events})
    second = await client.post("/events/ingest", json={"events": events})

    assert first.json()["accepted"] == 5
    assert second.json()["duplicates"] == 5
    assert second.json()["accepted"] == 0


@pytest.mark.asyncio
async def test_batch_size_over_500_returns_400(client):
    events = [make_test_event() for _ in range(501)]

    response = await client.post("/events/ingest", json={"events": events})

    assert response.status_code == 400


@pytest.mark.asyncio
async def test_malformed_event_type_returns_partial_success(client):
    valid_event = make_test_event()
    invalid_event = make_test_event(event_type="NOT_A_REAL_EVENT")

    response = await client.post("/events/ingest", json={"events": [valid_event, invalid_event]})

    assert response.status_code == 200
    assert response.json()["accepted"] == 1
    assert response.json()["rejected"] == 1


@pytest.mark.asyncio
async def test_empty_store_returns_zeros(client):
    response = await client.get("/stores/STORE_EMPTY_TEST/metrics")

    data = response.json()
    assert response.status_code == 200
    assert data["unique_visitors"] == 0
    assert data["conversion_rate"] == 0.0
    assert data["conversion_rate"] is not None


@pytest.mark.asyncio
async def test_all_staff_clip(client):
    staff_events = [make_test_event(is_staff=True) for _ in range(10)]

    await client.post("/events/ingest", json={"events": staff_events})
    response = await client.get("/stores/ST1008/metrics")

    assert response.json()["unique_visitors"] == 0
    assert response.json()["conversion_rate"] == 0.0


@pytest.mark.asyncio
async def test_reentry_no_double_count(client):
    entry = make_test_event(event_type="ENTRY", visitor_id="VIS_abc123")
    reentry = make_test_event(event_type="REENTRY", visitor_id="VIS_abc123")

    await client.post("/events/ingest", json={"events": [entry, reentry]})
    response = await client.get("/stores/ST1008/funnel")

    funnel = response.json()["funnel"]
    assert funnel[0]["visitors"] == 1
