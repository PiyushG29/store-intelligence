from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

try:
    from sqlalchemy import Column, Float, Integer, MetaData, Table, Text
except ModuleNotFoundError:
    Column = Float = Integer = MetaData = Table = Text = None


ALLOWED_EVENT_TYPES = {
    "ENTRY",
    "EXIT",
    "ZONE_ENTER",
    "ZONE_EXIT",
    "ZONE_DWELL",
    "BILLING_QUEUE_JOIN",
    "BILLING_QUEUE_ABANDON",
    "REENTRY",
}


if MetaData is not None:
    sqlalchemy_metadata = MetaData()
    events_table = Table(
        "events",
        sqlalchemy_metadata,
        Column("event_id", Text, primary_key=True),
        Column("store_id", Text, nullable=False),
        Column("camera_id", Text, nullable=False),
        Column("visitor_id", Text, nullable=False),
        Column("event_type", Text, nullable=False),
        Column("timestamp", Text, nullable=False),
        Column("zone_id", Text),
        Column("dwell_ms", Integer, nullable=False, default=0),
        Column("is_staff", Integer, nullable=False, default=0),
        Column("confidence", Float, nullable=False),
        Column("queue_depth", Integer),
        Column("sku_zone", Text),
        Column("session_seq", Integer, nullable=False, default=0),
        Column("raw_metadata", Text, default="{}"),
    )
    pos_transactions_table = Table(
        "pos_transactions",
        sqlalchemy_metadata,
        Column("order_id", Text, primary_key=True),
        Column("store_id", Text, nullable=False),
        Column("store_name", Text),
        Column("city", Text),
        Column("timestamp", Text, nullable=False),
        Column("gmv", Float, default=0),
    )
else:
    sqlalchemy_metadata = None
    events_table = None
    pos_transactions_table = None


class EventMetadata(BaseModel):
    queue_depth: int | None = None
    sku_zone: str | None = None
    session_seq: int = 0

    model_config = ConfigDict(extra="allow")


class StoreEvent(BaseModel):
    event_id: str
    store_id: str
    camera_id: str
    visitor_id: str
    event_type: str
    timestamp: datetime
    zone_id: str | None = None
    dwell_ms: int = 0
    is_staff: bool = False
    confidence: float
    metadata: EventMetadata = Field(default_factory=EventMetadata)

    @field_validator("event_type")
    @classmethod
    def validate_event_type(cls, value: str) -> str:
        if value not in ALLOWED_EVENT_TYPES:
            raise ValueError(f"Unknown event_type: {value}")
        return value

    @field_validator("confidence")
    @classmethod
    def validate_confidence(cls, value: float) -> float:
        if not 0.0 <= value <= 1.0:
            raise ValueError("confidence must be 0-1")
        return value

    @field_validator("dwell_ms")
    @classmethod
    def validate_dwell_ms(cls, value: int) -> int:
        if value < 0:
            raise ValueError("dwell_ms must be non-negative")
        return value


class IngestRequest(BaseModel):
    events: list[dict[str, Any] | StoreEvent]


class IngestResponse(BaseModel):
    accepted: int
    rejected: int
    duplicates: int
    errors: list[dict[str, Any]]
