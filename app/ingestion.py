import json
import logging
from datetime import timezone

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import text

from app.models import IngestRequest, IngestResponse, StoreEvent


logger = logging.getLogger(__name__)


def event_to_row(event: StoreEvent) -> dict[str, object]:
    metadata = event.metadata.model_dump()
    timestamp = event.timestamp.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "event_id": event.event_id,
        "store_id": event.store_id,
        "camera_id": event.camera_id,
        "visitor_id": event.visitor_id,
        "event_type": event.event_type,
        "timestamp": timestamp,
        "zone_id": event.zone_id,
        "dwell_ms": event.dwell_ms,
        "is_staff": int(event.is_staff),
        "confidence": event.confidence,
        "queue_depth": event.metadata.queue_depth,
        "sku_zone": event.metadata.sku_zone,
        "session_seq": event.metadata.session_seq,
        "raw_metadata": json.dumps(metadata, separators=(",", ":")),
    }


async def ingest_events(request: IngestRequest, db: AsyncSession) -> IngestResponse:
    if len(request.events) > 500:
        raise HTTPException(status_code=400, detail="Batch size exceeds 500")

    accepted = 0
    rejected = 0
    duplicates = 0
    errors: list[dict[str, str]] = []
    dialect_name = db.get_bind().dialect.name
    insert_sql = """
        INSERT OR IGNORE INTO events
        (event_id, store_id, camera_id, visitor_id, event_type,
         timestamp, zone_id, dwell_ms, is_staff, confidence,
         queue_depth, sku_zone, session_seq, raw_metadata)
        VALUES
        (:event_id, :store_id, :camera_id, :visitor_id, :event_type,
         :timestamp, :zone_id, :dwell_ms, :is_staff, :confidence,
         :queue_depth, :sku_zone, :session_seq, :raw_metadata)
    """
    if dialect_name == "postgresql":
        insert_sql = """
            INSERT INTO events
            (event_id, store_id, camera_id, visitor_id, event_type,
             timestamp, zone_id, dwell_ms, is_staff, confidence,
             queue_depth, sku_zone, session_seq, raw_metadata)
            VALUES
            (:event_id, :store_id, :camera_id, :visitor_id, :event_type,
             :timestamp, :zone_id, :dwell_ms, :is_staff, :confidence,
             :queue_depth, :sku_zone, :session_seq, :raw_metadata)
            ON CONFLICT (event_id) DO NOTHING
        """

    for event in request.events:
        try:
            if not isinstance(event, StoreEvent):
                event = StoreEvent.model_validate(event)
            result = await db.execute(
                text(insert_sql),
                event_to_row(event),
            )
            if result.rowcount == 0:
                duplicates += 1
            else:
                accepted += 1
        except ValidationError as exc:
            rejected += 1
            event_id = event.event_id if isinstance(event, StoreEvent) else event.get("event_id", "UNKNOWN")
            store_id = event.store_id if isinstance(event, StoreEvent) else event.get("store_id", "UNKNOWN")
            errors.append({"event_id": event_id, "error": str(exc)})
            logger.info("event_ingest_rejected", extra={"store_id": store_id})
        except SQLAlchemyError:
            await db.rollback()
            raise

    await db.commit()
    return IngestResponse(
        accepted=accepted,
        rejected=rejected,
        duplicates=duplicates,
        errors=errors,
    )
