from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import text


async def get_total_sessions(store_id: str, db: AsyncSession) -> int:
    result = await db.execute(
        text(
            """
            SELECT COUNT(DISTINCT visitor_id)
            FROM events
            WHERE store_id=:store_id AND event_type='ENTRY' AND is_staff=0
            """
        ),
        {"store_id": store_id},
    )
    return result.scalar() or 0


async def get_heatmap(store_id: str, db: AsyncSession) -> dict:
    zone_stats = await db.execute(
        text(
            """
            SELECT
                zone_id,
                COUNT(DISTINCT visitor_id) AS visit_frequency,
                AVG(dwell_ms) AS avg_dwell_ms
            FROM events
            WHERE store_id=:store_id
              AND event_type IN ('ZONE_ENTER','ZONE_DWELL')
              AND is_staff=0
              AND zone_id IS NOT NULL
            GROUP BY zone_id
            """
        ),
        {"store_id": store_id},
    )
    rows = zone_stats.mappings().all()
    total_sessions = await get_total_sessions(store_id, db)

    if not rows:
        return {"store_id": store_id, "zones": [], "data_confidence": "LOW"}

    max_freq = max(row["visit_frequency"] for row in rows) or 1
    max_dwell = max(row["avg_dwell_ms"] or 0 for row in rows) or 1

    zones = []
    for row in rows:
        avg_dwell_ms = float(row["avg_dwell_ms"] or 0)
        zones.append(
            {
                "zone_id": row["zone_id"],
                "visit_frequency": row["visit_frequency"],
                "avg_dwell_ms": round(avg_dwell_ms, 0),
                "frequency_score": round(row["visit_frequency"] / max_freq * 100, 1),
                "dwell_score": round(avg_dwell_ms / float(max_dwell) * 100, 1),
            }
        )

    return {
        "store_id": store_id,
        "zones": zones,
        "data_confidence": "HIGH" if total_sessions >= 20 else "LOW",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
