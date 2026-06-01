import os
from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.sql import text


def normalize_database_url(url: str) -> str:
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if url.startswith("sqlite:///") and not url.startswith("sqlite+aiosqlite:///"):
        return url.replace("sqlite:///", "sqlite+aiosqlite:///", 1)
    return url


DATABASE_URL = normalize_database_url(
    os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./data/store_intelligence.db")
)

engine = create_async_engine(DATABASE_URL, future=True, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with AsyncSessionLocal() as session:
        yield session


async def init_db() -> None:
    async with engine.begin() as connection:
        await connection.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS events (
                    event_id TEXT PRIMARY KEY,
                    store_id TEXT NOT NULL,
                    camera_id TEXT NOT NULL,
                    visitor_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    zone_id TEXT,
                    dwell_ms INTEGER NOT NULL DEFAULT 0,
                    is_staff INTEGER NOT NULL DEFAULT 0,
                    confidence REAL NOT NULL,
                    queue_depth INTEGER,
                    sku_zone TEXT,
                    session_seq INTEGER NOT NULL DEFAULT 0,
                    raw_metadata TEXT DEFAULT '{}'
                )
                """
            )
        )
        await connection.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS idx_events_store_type_time
                ON events (store_id, event_type, timestamp)
                """
            )
        )
        await connection.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS idx_events_store_zone_time
                ON events (store_id, zone_id, timestamp)
                """
            )
        )
        await connection.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS pos_transactions (
                    order_id TEXT PRIMARY KEY,
                    store_id TEXT NOT NULL,
                    store_name TEXT,
                    city TEXT,
                    timestamp TEXT NOT NULL,
                    gmv REAL DEFAULT 0
                )
                """
            )
        )
        await connection.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS idx_pos_store_time
                ON pos_transactions (store_id, timestamp)
                """
            )
        )


async def close_db() -> None:
    await engine.dispose()
