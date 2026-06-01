# Engineering Choices

## Decision 1: Detection Model - YOLOv11n + ByteTrack

**Options considered:**

- YOLOv8n: mature, widely documented, and strong enough for person detection.
- YOLOv11n: newer nano model in the same `ultralytics` ecosystem, small enough for CPU-oriented challenge machines.
- RT-DETR-L: attractive accuracy profile, but substantially heavier and riskier without guaranteed GPU access.

**What AI suggested:**

The AI asked for a comparison across inference speed, person accuracy, and ByteTrack integration. A conservative AI answer would often pick YOLOv8n because examples are everywhere. A more accuracy-driven answer might recommend RT-DETR-L. For this challenge, I selected YOLOv11n.

**What I chose and why:**

I chose YOLOv11n with ByteTrack through `model.track(..., tracker="bytetrack.yaml")`. The reason is operational certainty. The pipeline must be understandable, runnable in Docker, and practical within a 48-hour hackathon window. ByteTrack is built into the `ultralytics` flow, so there is no separate tracking service to tune. OSNet is only used for cross-camera or re-entry identity matching, not for every tracker association, which keeps the main frame loop simpler.

## Decision 2: Re-ID and staff filtering

**Options considered:**

- Face recognition: rejected because the problem statement says faces are blurred.
- Gait analysis: rejected because it is compute-heavy and unreliable with short retail clips.
- Appearance embeddings: chosen for re-entry and cross-camera matching.
- Uniform-color heuristic: chosen for staff exclusion.

**What AI suggested:**

It explicitly recommended OSNet from `torchreid` and a cosine threshold of `0.75` for recent exits. It also suggested HSV dominant-color matching for staff uniforms. I implemented that design, with a fallback color-histogram embedding so development checks can run even before `torchreid` is installed.

**What I chose and why:**

I kept the OSNet threshold at `0.75` and the re-entry window at five minutes. This aligns with the challenge instructions and is easy to explain. For staff classification, `StaffClassifier` only uses the upper-body crop, because shirts are more likely to carry uniform color than the full bounding box. The hue range is configurable in `data/store_layout.json`, so the implementation can be tuned after inspecting the actual Brigade Road footage.

## Decision 3: Event Schema Design

**Options considered:**

- Flat events table with all analytics fields as columns.
- Events table with a single metadata JSON or JSONB column.
- Separate tables per event type, such as entries, zone events, billing events, and anomalies.

**What AI suggested:**

The challenge schema uses nested metadata, and AI review commonly recommends JSONB for flexibility. That is reasonable when event fields are still evolving.

**What I chose and why:**

I preserved the external event schema exactly for JSONL and API ingestion, but flattened `queue_depth`, `sku_zone`, and `session_seq` inside the database. `queue_depth` is used in anomaly detection, `sku_zone` is useful for heatmap and merchandising analysis, and `session_seq` helps preserve visitor event ordering. The trade-off is less schema flexibility, but the payoff is simpler SQL and faster aggregations. `raw_metadata` remains available for future fields.

## Decision 4: POS Correlation Strategy

**Options considered:**

- Pre-load POS CSV into the API database and query it during metrics computation.
- Stream-join CCTV events and POS transactions with Redis or Kafka-like infrastructure.
- Build a separate correlation microservice.

**What AI suggested:**

A more elaborate architecture might use a stream join with sorted sets for the five-minute billing window. That would be elegant if POS data arrived live. Here, the source is a static CSV: `Brigade_Bangalore_10_April_26.csv`.

**What I chose and why:**

I load the CSV into `pos_transactions` at FastAPI startup and deduplicate by `order_id`, producing 24 unique orders. Conversion is computed by finding visitors in `BILLING_COUNTER` within five minutes before each transaction. This is deliberately boring, which is a virtue here: the rule is transparent, the code is small, and the judge can inspect it quickly.

## Decision 5: Production packaging and tests

**Options considered:**

- Single all-in-one container.
- Separate API, database, dashboard, and optional pipeline containers.
- Local-only SQLite deployment.

**What AI suggested:**

It provided a Docker Compose shape with PostgreSQL, API, and dashboard services. I followed that structure and kept the pipeline as an optional profile so demos can run without immediately processing large videos.

**What I chose and why:**

Production uses `docker compose up --build` with PostgreSQL health checks and API migrations before startup. Tests focus on ingestion idempotency, 500-event batches, malformed event partial success, empty metrics, staff exclusion, and re-entry deduplication. Those are the highest-risk behaviors for this challenge because they directly affect scoring metrics.
