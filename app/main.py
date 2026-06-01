import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.anomalies import get_anomalies
from app.db import AsyncSessionLocal, close_db, get_db, init_db
from app.funnel import get_funnel
from app.health import get_health
from app.heatmap import get_heatmap
from app.ingestion import ingest_events
from app.middleware import RequestLoggingMiddleware, configure_logging
from app.metrics import get_store_metrics
from app.models import IngestRequest, IngestResponse
from app.pos_loader import load_pos_transactions


POS_CSV_PATH = Path("data/Brigade_Bangalore_10_April_26.csv")


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging()
    await init_db()
    async with AsyncSessionLocal() as session:
        await load_pos_transactions(session, POS_CSV_PATH)
    yield
    await close_db()


app = FastAPI(
    title="Purplle Store Intelligence API",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RequestLoggingMiddleware)


@app.exception_handler(SQLAlchemyError)
async def database_exception_handler(_, __) -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={
            "status": "unhealthy",
            "error": "database_unavailable",
            "message": "Database connection failed - do not retry immediately",
        },
    )


@app.get("/health")
async def health(db: AsyncSession = Depends(get_db)) -> dict:
    return await get_health(db)


@app.post("/events/ingest", response_model=IngestResponse)
async def events_ingest(
    request: IngestRequest,
    db: AsyncSession = Depends(get_db),
) -> IngestResponse:
    return await ingest_events(request, db)


@app.get("/stores/{store_id}/metrics")
async def store_metrics(store_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    return await get_store_metrics(store_id, db)


@app.get("/stores/{store_id}/funnel")
async def store_funnel(store_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    return await get_funnel(store_id, db)


@app.get("/stores/{store_id}/heatmap")
async def store_heatmap(store_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    return await get_heatmap(store_id, db)


@app.get("/stores/{store_id}/anomalies")
async def store_anomalies(store_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    return await get_anomalies(store_id, db)


@app.get("/stores/{store_id}/stream")
async def metric_stream(store_id: str) -> StreamingResponse:
    """Server-Sent Events endpoint for the live dashboard."""

    async def event_generator():
        while True:
            async with AsyncSessionLocal() as db:
                metrics = await get_store_metrics(store_id, db)
            yield f"data: {json.dumps(metrics)}\n\n"
            await asyncio.sleep(5)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
