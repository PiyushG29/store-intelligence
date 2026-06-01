import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


VALID_EVENT_TYPES = {
    "ENTRY",
    "EXIT",
    "ZONE_ENTER",
    "ZONE_EXIT",
    "ZONE_DWELL",
    "BILLING_QUEUE_JOIN",
    "BILLING_QUEUE_ABANDON",
    "REENTRY",
}


def _convert_to_json_serializable(obj: Any) -> Any:
    """Convert numpy and other non-JSON-serializable types to JSON-serializable types."""
    try:
        import numpy as np
        if isinstance(obj, (np.integer, np.int64, np.int32)):
            return int(obj)
        if isinstance(obj, (np.floating, np.float64, np.float32)):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
    except ImportError:
        pass
    
    if isinstance(obj, dict):
        return {k: _convert_to_json_serializable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_convert_to_json_serializable(item) for item in obj]
    
    return obj


def _format_timestamp(timestamp: datetime) -> str:
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    return timestamp.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_event(
    store_id: str,
    camera_id: str,
    visitor_id: str,
    event_type: str,
    timestamp: datetime,
    zone_id: str | None = None,
    dwell_ms: int = 0,
    is_staff: bool = False,
    confidence: float = 0.9,
    queue_depth: int | None = None,
    sku_zone: str | None = None,
    session_seq: int = 0,
    metadata_extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if event_type not in VALID_EVENT_TYPES:
        raise ValueError(f"Unsupported event_type: {event_type}")

    metadata = {
        "queue_depth": queue_depth,
        "sku_zone": sku_zone,
        "session_seq": session_seq,
    }
    if metadata_extra:
        metadata.update(_convert_to_json_serializable(metadata_extra))

    return {
        "event_id": str(uuid.uuid4()),
        "store_id": store_id,
        "camera_id": camera_id,
        "visitor_id": visitor_id,
        "event_type": event_type,
        "timestamp": _format_timestamp(timestamp),
        "zone_id": zone_id,
        "dwell_ms": int(dwell_ms or 0),
        "is_staff": bool(is_staff),
        "confidence": round(float(confidence), 3),
        "metadata": metadata,
    }


class EventEmitter:
    def __init__(self, output_path: str | Path):
        self.path = Path(output_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.session_seq: dict[str, int] = {}

    def emit(self, event_dict: dict[str, Any]) -> None:
        visitor_id = event_dict["visitor_id"]
        self.session_seq[visitor_id] = self.session_seq.get(visitor_id, 0) + 1
        event_dict.setdefault("metadata", {})
        event_dict["metadata"]["session_seq"] = self.session_seq[visitor_id]

        # Ensure all values are JSON serializable
        event_dict = _convert_to_json_serializable(event_dict)

        with self.path.open("a", encoding="utf-8") as output_file:
            output_file.write(json.dumps(event_dict, separators=(",", ":")) + "\n")
