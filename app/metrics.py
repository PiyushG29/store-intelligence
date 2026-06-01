from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import text


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


async def get_store_metrics(store_id: str, db: AsyncSession) -> dict:
    unique_visitors_result = await db.execute(
        text(
            """
            SELECT COUNT(DISTINCT visitor_id) AS total
            FROM events
            WHERE store_id = :store_id
              AND event_type = 'ENTRY'
              AND is_staff = 0
            """
        ),
        {"store_id": store_id},
    )
    total_visitors = unique_visitors_result.scalar() or 0

    converted = await count_converted_visitors(store_id, db)
    conversion_rate = (converted / total_visitors) if total_visitors > 0 else 0.0

    zone_dwell_result = await db.execute(
        text(
            """
            SELECT zone_id, AVG(dwell_ms) AS avg_dwell_ms, COUNT(*) AS visit_count
            FROM events
            WHERE store_id = :store_id
              AND event_type IN ('ZONE_DWELL', 'ZONE_EXIT')
              AND is_staff = 0
              AND zone_id IS NOT NULL
            GROUP BY zone_id
            """
        ),
        {"store_id": store_id},
    )
    avg_dwell_per_zone = {
        row["zone_id"]: {
            "avg_dwell_ms": round(float(row["avg_dwell_ms"] or 0), 0),
            "visit_count": row["visit_count"],
        }
        for row in zone_dwell_result.mappings()
    }

    recent_queue_cutoff = (datetime.now(timezone.utc) - timedelta(minutes=5)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    queue_result = await db.execute(
        text(
            """
            SELECT MAX(queue_depth)
            FROM events
            WHERE store_id = :store_id
              AND event_type = 'BILLING_QUEUE_JOIN'
              AND timestamp > :recent_queue_cutoff
            """
        ),
        {"store_id": store_id, "recent_queue_cutoff": recent_queue_cutoff},
    )
    current_queue_depth = queue_result.scalar() or 0

    abandon_result = await db.execute(
        text(
            """
            SELECT
                COUNT(CASE WHEN event_type='BILLING_QUEUE_ABANDON' THEN 1 END) AS abandoned,
                COUNT(CASE WHEN event_type='BILLING_QUEUE_JOIN' THEN 1 END) AS joined
            FROM events
            WHERE store_id=:store_id AND is_staff=0
            """
        ),
        {"store_id": store_id},
    )
    abandon_row = abandon_result.mappings().first() or {"abandoned": 0, "joined": 0}
    abandonment_rate = (
        abandon_row["abandoned"] / abandon_row["joined"] if abandon_row["joined"] > 0 else 0.0
    )

    return {
        "store_id": store_id,
        "timestamp": utc_now_iso(),
        "unique_visitors": total_visitors,
        "converted_visitors": converted,
        "conversion_rate": round(conversion_rate, 4),
        "avg_dwell_per_zone": avg_dwell_per_zone,
        "current_queue_depth": current_queue_depth,
        "abandonment_rate": round(abandonment_rate, 4),
    }


async def count_converted_visitors(store_id: str, db: AsyncSession) -> int:
    txn_result = await db.execute(
        text(
            """
            SELECT timestamp
            FROM pos_transactions
            WHERE store_id = :store_id
            ORDER BY timestamp
            """
        ),
        {"store_id": store_id},
    )
    transactions = txn_result.scalars().all()

    converted_visitors: set[str] = set()
    for txn_time in transactions:
        txn_dt = datetime.fromisoformat(txn_time.replace("Z", "+00:00"))
        window_start = (txn_dt - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
        billing_visitors = await db.execute(
            text(
                """
                SELECT DISTINCT visitor_id
                FROM events
                WHERE store_id = :store_id
                  AND zone_id = 'BILLING_COUNTER'
                  AND is_staff = 0
                  AND timestamp BETWEEN :window_start AND :txn_time
                """
            ),
            {"store_id": store_id, "window_start": window_start, "txn_time": txn_time},
        )
        converted_visitors.update(row[0] for row in billing_visitors)

    return len(converted_visitors)


async def get_conversion_rate_window(store_id: str, db: AsyncSession, hours: int) -> float:
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    visitors_result = await db.execute(
        text(
            """
            SELECT COUNT(DISTINCT visitor_id)
            FROM events
            WHERE store_id=:store_id
              AND event_type='ENTRY'
              AND is_staff=0
              AND timestamp > :cutoff
            """
        ),
        {"store_id": store_id, "cutoff": cutoff},
    )
    visitors = visitors_result.scalar() or 0
    if visitors == 0:
        return 0.0

    converted = await count_converted_visitors(store_id, db)
    return converted / visitors
