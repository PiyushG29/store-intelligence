from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import text


def parse_iso_z(timestamp: str) -> datetime:
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00"))


async def get_health(db: AsyncSession) -> dict:
    stores_health = []
    try:
        result = await db.execute(
            text(
                """
                SELECT store_id, MAX(timestamp) AS last_event
                FROM events
                GROUP BY store_id
                """
            )
        )
        now = datetime.now(timezone.utc)
        for row in result.mappings():
            last = parse_iso_z(row["last_event"])
            lag_minutes = (now - last).total_seconds() / 60
            stores_health.append(
                {
                    "store_id": row["store_id"],
                    "last_event_timestamp": row["last_event"],
                    "feed_status": "STALE_FEED" if lag_minutes > 10 else "OK",
                    "lag_minutes": round(lag_minutes, 1),
                }
            )
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "unhealthy",
                "error": "database_unavailable",
                "message": "Database connection failed - do not retry immediately",
            },
        ) from exc

    return {
        "status": "healthy",
        "database": "healthy",
        "stores": stores_health,
        "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
