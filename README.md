# Store Intelligence

Real-time retail store intelligence platform combining computer vision, event streaming, analytics APIs, and a live dashboard.

## Completed Stages

### Stage 1: Detection Layer

- YOLO11n detection with ByteTrack.
- Re-ID tracking with OSNet.
- Staff classification via HSV hue analysis.
- Processed 5 camera recordings (`CAM 1.mp4` to `CAM 5.mp4`).
- Generated 793+ structured events.

### Stage 2: Event Stream

- Event schema defined with full metadata.
- Events emitted to `data/events.jsonl` (JSONL format).
- Supported event types:
  - `ENTRY`
  - `EXIT`
  - `ZONE_ENTER`
  - `ZONE_EXIT`
  - `ZONE_DWELL`
  - `REENTRY`
  - `BILLING_QUEUE_JOIN`
  - `BILLING_QUEUE_ABANDON`
- Per-session visitor tokens (example: `VIS_5FF118`).
- Staff/visitor classification included in stream.

### Stage 3: Intelligence API

- FastAPI service running at `http://0.0.0.0:8000`.
- SQLite persistence for event storage.
- 873 events ingested successfully.

Active API endpoints:

- `GET /health` - system health check.
- `POST /events/ingest` - event ingestion.
- `GET /stores/{id}/metrics` - real-time metrics.
- `GET /stores/{id}/funnel` - conversion funnel analysis.
- `GET /stores/{id}/heatmap` - zone activity heatmap.
- `GET /stores/{id}/anomalies` - anomaly detection.
- `GET /stores/{id}/stream` - event WebSocket stream.

Current metrics snapshot:

- Unique visitors: 36
- Store status: Healthy
- Latest event: `2026-05-31T06:06:17Z`

### Stage 4: Live Dashboard

- React + Vite dashboard available in `dashboard/`.
- Dev URL: `http://localhost:5173`.
- WebSocket stream: `ws://localhost:8000/stores/ST1008/stream`.

## Technology Stack

| Component | Choice | Reason |
| --- | --- | --- |
| Detector | YOLOv11n via `ultralytics` | Small, fast, CPU-capable nano model. |
| Tracker | ByteTrack | Integrated through `model.track()` in `ultralytics`. |
| Re-ID | OSNet via `torchreid` | Robust appearance embeddings for multi-camera continuity. |
| Staff filter | HSV uniform classifier | Configurable dominant upper-body hue segmentation. |
| API | FastAPI | High-performance async API framework with OpenAPI support. |
| Frontend | React + Vite | Fast local iteration and WebSocket-friendly UI updates. |

## Quick Start

Install Python dependencies:

```bash
pip install -r requirements.txt
```

Run pipeline:

```bash
bash pipeline/run.sh
```

Run API:

```bash
uvicorn app.main:app --reload
```

Run dashboard:

```bash
cd dashboard
npm install
npm run dev
```

## Quick Access

- API docs (Swagger): `http://localhost:8000/docs`
- Raw event data: `data/events.jsonl`
- Metrics endpoint: `http://localhost:8000/stores/ST1008/metrics`

Example API calls:

```bash
curl http://localhost:8000/health
curl http://localhost:8000/stores/ST1008/metrics
curl http://localhost:8000/stores/ST1008/funnel
curl http://localhost:8000/stores/ST1008/heatmap
curl http://localhost:8000/stores/ST1008/anomalies
```

Direct single-clip invocation:

```bash
python pipeline/detect.py \
  --clip data/clips/example.mp4 \
  --store-id ST1008 \
  --camera-id CAM_ENTRY_01 \
  --layout data/store_layout.json \
  --output data/events.jsonl
```

## Production Deployment

Run full stack with Docker Compose:

```bash
docker compose up --build
```

Containerized components:

- FastAPI + Uvicorn (port 8000)
- PostgreSQL database
- Nginx reverse proxy
- React dashboard (served in container)

## Project Structure

- `pipeline/` - detection, tracking, emission, and staff classification.
- `app/` - FastAPI server and intelligence logic.
- `dashboard/` - live frontend UI.
- `data/` - event streams, layouts, and sample data.
- `alembic/` - database migrations.

## Core Outputs

- `data/store_layout.json` defines cameras, zones, staff identifiers, and uniform hue.
- `data/events.jsonl` stores emitted events in JSONL format.
- `data/Brigade_Bangalore_10_April_26.csv` contains POS reference data.
