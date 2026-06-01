import json
import logging
import re
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


logger = logging.getLogger("store_intel")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "level": record.levelname,
            "message": record.getMessage(),
            "logger": record.name,
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%SZ"),
        }
        for key in (
            "trace_id",
            "store_id",
            "endpoint",
            "method",
            "latency_ms",
            "status_code",
            "event_count",
        ):
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        return json.dumps(payload, separators=(",", ":"))


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        trace_id = request.headers.get("x-trace-id", str(uuid.uuid4())[:8])
        store_id = self._extract_store_id(request)
        event_count = await self._extract_event_count(request)
        start = time.time()
        response = await call_next(request)
        latency_ms = round((time.time() - start) * 1000, 2)

        logger.info(
            "request_completed",
            extra={
                "trace_id": trace_id,
                "store_id": store_id,
                "endpoint": str(request.url.path),
                "method": request.method,
                "status_code": response.status_code,
                "latency_ms": latency_ms,
                "event_count": event_count,
            },
        )
        response.headers["X-Trace-Id"] = trace_id
        return response

    def _extract_store_id(self, request: Request) -> str:
        if request.path_params:
            return request.path_params.get("store_id", "N/A")
        match = re.search(r"/stores/([^/]+)", request.url.path)
        return match.group(1) if match else "N/A"

    async def _extract_event_count(self, request: Request) -> int | None:
        if request.method != "POST" or request.url.path != "/events/ingest":
            return None
        try:
            body = await request.json()
        except Exception:
            return None
        events = body.get("events") if isinstance(body, dict) else None
        return len(events) if isinstance(events, list) else None
