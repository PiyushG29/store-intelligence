from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import text

from app.metrics import count_converted_visitors


def drop_off(previous: int, current: int) -> float:
    if previous == 0:
        return 0.0
    return round((previous - current) / previous * 100, 1)


async def get_funnel(store_id: str, db: AsyncSession) -> dict:
    entries = await db.execute(
        text(
            """
            SELECT COUNT(DISTINCT visitor_id)
            FROM events
            WHERE store_id=:store_id AND event_type='ENTRY' AND is_staff=0
            """
        ),
        {"store_id": store_id},
    )
    total_entries = entries.scalar() or 0

    zone_visitors = await db.execute(
        text(
            """
            SELECT COUNT(DISTINCT visitor_id)
            FROM events
            WHERE store_id=:store_id AND event_type='ZONE_ENTER' AND is_staff=0
            """
        ),
        {"store_id": store_id},
    )
    total_zone_visitors = zone_visitors.scalar() or 0

    billing_visitors = await db.execute(
        text(
            """
            SELECT COUNT(DISTINCT visitor_id)
            FROM events
            WHERE store_id=:store_id
              AND event_type IN ('BILLING_QUEUE_JOIN', 'ZONE_ENTER')
              AND zone_id='BILLING_COUNTER'
              AND is_staff=0
            """
        ),
        {"store_id": store_id},
    )
    total_billing = billing_visitors.scalar() or 0
    converted = await count_converted_visitors(store_id, db)

    return {
        "store_id": store_id,
        "funnel": [
            {"stage": "Entry", "visitors": total_entries, "drop_off_pct": 0.0},
            {
                "stage": "Zone Visit",
                "visitors": total_zone_visitors,
                "drop_off_pct": drop_off(total_entries, total_zone_visitors),
            },
            {
                "stage": "Billing Queue",
                "visitors": total_billing,
                "drop_off_pct": drop_off(total_zone_visitors, total_billing),
            },
            {
                "stage": "Purchase",
                "visitors": converted,
                "drop_off_pct": drop_off(total_billing, converted),
            },
        ],
        "overall_conversion_rate": round(converted / total_entries, 4) if total_entries > 0 else 0.0,
    }
