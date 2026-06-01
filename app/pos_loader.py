import csv
import logging
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import text


logger = logging.getLogger(__name__)


def parse_pos_timestamp(order_date: str, order_time: str) -> str:
    parsed = datetime.strptime(f"{order_date} {order_time}", "%d-%m-%Y %H:%M:%S")
    return parsed.replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


async def load_pos_transactions(db: AsyncSession, csv_path: str | Path) -> int:
    path = Path(csv_path)
    if not path.exists():
        logger.warning("POS CSV missing: %s", path)
        return 0

    unique_orders: dict[str, dict[str, object]] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        for row in reader:
            order_id = row.get("order_id")
            if not order_id or order_id in unique_orders:
                continue
            unique_orders[order_id] = {
                "order_id": order_id,
                "store_id": row.get("store_id", "ST1008"),
                "store_name": row.get("store_name"),
                "city": row.get("city"),
                "timestamp": parse_pos_timestamp(row["order_date"], row["order_time"]),
                "gmv": float(row.get("GMV") or 0),
            }

    dialect_name = db.get_bind().dialect.name
    insert_sql = """
        INSERT OR IGNORE INTO pos_transactions
        (order_id, store_id, store_name, city, timestamp, gmv)
        VALUES (:order_id, :store_id, :store_name, :city, :timestamp, :gmv)
    """
    if dialect_name == "postgresql":
        insert_sql = """
            INSERT INTO pos_transactions
            (order_id, store_id, store_name, city, timestamp, gmv)
            VALUES (:order_id, :store_id, :store_name, :city, :timestamp, :gmv)
            ON CONFLICT (order_id) DO NOTHING
        """

    for transaction in unique_orders.values():
        await db.execute(
            text(insert_sql),
            transaction,
        )

    await db.commit()
    logger.info("Loaded %s POS transactions for ST1008", len(unique_orders))
    return len(unique_orders)
