# System Design - Store Intelligence Pipeline

## Architecture Overview

The system comprises four layers that map directly to the hackathon parts already implemented:

1. **Detection Layer** - `pipeline/detect.py` processes raw CCTV clips with YOLOv11n, ByteTrack, OSNet-style Re-ID, centroid zone mapping, dwell tracking, and HSV staff filtering.
2. **Event Stream** - `pipeline/emit.py` writes structured JSONL events for `ENTRY`, `EXIT`, `ZONE_ENTER`, `ZONE_EXIT`, `ZONE_DWELL`, `BILLING_QUEUE_JOIN`, `BILLING_QUEUE_ABANDON`, and `REENTRY`.
3. **Intelligence API** - `app/main.py` exposes FastAPI endpoints backed by async SQLAlchemy. SQLite is the local default, while production uses PostgreSQL through `DATABASE_URL`.
4. **Production Runtime** - `docker-compose.yml` runs PostgreSQL, the API container, the optional pipeline profile, and a minimal React dashboard container.

The main goal is to keep the interface between computer vision and analytics stable. The detection pipeline only has to emit the challenge event schema; the API does not care whether the source events came from real CCTV, a replay file, or synthetic tests.

## Data Flow

Raw video enters `pipeline/detect.py`. Each frame is read with OpenCV, then passed to `ultralytics` YOLOv11n using `model.track(..., tracker="bytetrack.yaml")`. ByteTrack produces camera-local `track_id` values. `pipeline/tracker.py` maps each track to a durable `visitor_id`; when `torchreid` is available it loads OSNet `osnet_x0_25`, and when heavyweight dependencies are missing it falls back to a deterministic HSV histogram embedding so local smoke tests still run.

For each tracked person, the centroid is checked against `data/store_layout.json`. Zone changes create `ZONE_ENTER` and `ZONE_EXIT`; continuous presence creates `ZONE_DWELL` every 30 seconds; entry-line crossings create `ENTRY` and `EXIT`; a matched recent exit creates `REENTRY`. Staff are flagged by `pipeline/staff_classifier.py` using the upper-body crop and the configured hue range `[100, 130]`.

Events are written to `data/events.jsonl`, then posted in batches of at most 500 to `POST /events/ingest`. The API stores events idempotently by `event_id`. Metrics endpoints aggregate the event table in real time and correlate with the POS CSV loaded into `pos_transactions` at startup.

## Database Schema

The implemented schema has two production tables:

- `events`: primary key `event_id`; core fields `store_id`, `camera_id`, `visitor_id`, `event_type`, `timestamp`, `zone_id`, `dwell_ms`, `is_staff`, and `confidence`; flattened metadata columns `queue_depth`, `sku_zone`, and `session_seq`; plus `raw_metadata` for future compatibility.
- `pos_transactions`: one row per unique POS order from `Brigade_Bangalore_10_April_26.csv`, keyed by `order_id`, with `store_id`, `store_name`, `city`, UTC timestamp, and GMV.

The template mentions `sessions`; this implementation intentionally derives sessions from `visitor_id` and event history rather than storing a third table. That keeps ingestion simple and makes re-entry behavior explicit: `REENTRY` never creates a new funnel entry because the funnel counts distinct visitors with `ENTRY`.

## Key Design Decisions

### 1. SQLite for development, PostgreSQL for production

`app/db.py` normalizes `DATABASE_URL` so local runs use `sqlite+aiosqlite:///./data/store_intelligence.db`, while `docker-compose.yml` uses `postgresql+asyncpg://store_intel:store_intel@db/store_intel`. This keeps local development friction low without compromising the production story.

### 2. Async throughout

All API database work uses SQLAlchemy async sessions. The ingestion endpoint can accept 500 events per request without blocking the event loop on synchronous database calls. This matters because the pipeline emits many state changes in bursts when multiple people move between zones simultaneously.

### 3. POS correlation in SQL

The real POS CSV has 24 unique orders for `ST1008 / Brigade_Bangalore` on 10-Apr-2026. `app/pos_loader.py` loads one row per order at startup. `app/metrics.py` marks a visitor converted when they appear in `BILLING_COUNTER` during the five minutes before a POS transaction timestamp. Keeping POS data in the same database avoids a separate correlation service and keeps the rule inspectable.

## AI-Assisted Decisions

### Decision 1: Re-ID strategy

An earlier prompt asked for a comparison under blurred-face constraints. The selected approach uses appearance embeddings rather than faces. OSNet `osnet_x0_25` is a good compromise because it is lightweight and designed for person Re-ID. The final threshold remains `0.75` cosine similarity, matching the earlier specification, with a five-minute re-entry window.

### Decision 2: Event schema shape

The initial challenge schema has nested metadata. For the API table, I kept the external JSON schema unchanged but flattened the three queried metadata fields into columns. `queue_depth` powers queue-spike anomalies, `sku_zone` supports merchandising views, and `session_seq` preserves event ordering per visitor. The raw metadata is still stored as text for forward compatibility.

### Decision 3: Rule-based anomalies

The anomaly layer uses transparent rules: queue depth at least five, conversion drop over 20%, and no customer zone visit for more than 30 minutes. A statistical or ML detector would be attractive with weeks of history, but this challenge has one real POS day and missing CCTV clips. Rule-based alerts are easier to defend, test, and tune in a demo.
