from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import text

from app.metrics import get_conversion_rate_window


QUEUE_SPIKE_THRESHOLD = 5
CONVERSION_DROP_THRESHOLD = 0.20


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_now_iso() -> str:
    return utc_now().strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso_z(timestamp: str) -> datetime:
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00"))


async def get_anomalies(store_id: str, db: AsyncSession) -> dict:
    anomalies = []
    queue_cutoff = (utc_now() - timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M:%SZ")

    queue_result = await db.execute(
        text(
            """
            SELECT queue_depth AS max_q, timestamp
            FROM events
            WHERE store_id=:store_id
              AND event_type='BILLING_QUEUE_JOIN'
              AND timestamp > :queue_cutoff
            ORDER BY queue_depth DESC, timestamp DESC
            LIMIT 1
            """
        ),
        {"store_id": store_id, "queue_cutoff": queue_cutoff},
    )
    queue_row = queue_result.mappings().first()
    if queue_row and queue_row["max_q"] and queue_row["max_q"] >= QUEUE_SPIKE_THRESHOLD:
        anomalies.append(
            {
                "anomaly_type": "BILLING_QUEUE_SPIKE",
                "severity": "CRITICAL" if queue_row["max_q"] >= 8 else "WARN",
                "description": f"Queue depth at {queue_row['max_q']} people",
                "detected_at": utc_now_iso(),
                "suggested_action": (
                    "Open additional billing counter immediately. "
                    "Alert floor manager to redirect customers."
                ),
            }
        )

    today_rate = await get_conversion_rate_window(store_id, db, hours=1)
    baseline_rate = await get_conversion_rate_window(store_id, db, hours=8)
    if baseline_rate > 0:
        drop = (baseline_rate - today_rate) / baseline_rate
        if drop > CONVERSION_DROP_THRESHOLD:
            anomalies.append(
                {
                    "anomaly_type": "CONVERSION_DROP",
                    "severity": "WARN" if drop < 0.40 else "CRITICAL",
                    "description": f"Conversion rate dropped {round(drop * 100, 1)}% vs baseline",
                    "detected_at": utc_now_iso(),
                    "suggested_action": (
                        "Check if entry staff are engaging customers. "
                        "Review billing zone abandonment rate."
                    ),
                }
            )

    zone_activity = await db.execute(
        text(
            """
            SELECT zone_id, MAX(timestamp) AS last_visit
            FROM events
            WHERE store_id=:store_id
              AND event_type='ZONE_ENTER'
              AND is_staff=0
              AND zone_id NOT IN ('ENTRY_ZONE', 'BILLING_COUNTER')
            GROUP BY zone_id
            """
        ),
        {"store_id": store_id},
    )

    now = utc_now()
    for row in zone_activity.mappings():
        last = parse_iso_z(row["last_visit"])
        minutes_since = (now - last).total_seconds() / 60
        if minutes_since > 30:
            anomalies.append(
                {
                    "anomaly_type": "DEAD_ZONE",
                    "severity": "INFO",
                    "description": (
                        f"Zone {row['zone_id']} has had no visitors for "
                        f"{round(minutes_since)} minutes"
                    ),
                    "detected_at": utc_now_iso(),
                    "suggested_action": (
                        f"Consider placing a staff member near {row['zone_id']} "
                        "to engage customers. Review zone signage."
                    ),
                }
            )

    return {
        "store_id": store_id,
        "active_anomalies": anomalies,
        "checked_at": utc_now_iso(),
    }
