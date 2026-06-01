"""create part b tables

Revision ID: 0001_tables
Revises:
Create Date: 2026-05-30
"""

from alembic import op
import sqlalchemy as sa


revision = "0001_tables"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "events",
        sa.Column("event_id", sa.Text(), primary_key=True),
        sa.Column("store_id", sa.Text(), nullable=False),
        sa.Column("camera_id", sa.Text(), nullable=False),
        sa.Column("visitor_id", sa.Text(), nullable=False),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("timestamp", sa.Text(), nullable=False),
        sa.Column("zone_id", sa.Text(), nullable=True),
        sa.Column("dwell_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_staff", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("queue_depth", sa.Integer(), nullable=True),
        sa.Column("sku_zone", sa.Text(), nullable=True),
        sa.Column("session_seq", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("raw_metadata", sa.Text(), server_default="{}"),
    )
    op.create_index("idx_events_store_type_time", "events", ["store_id", "event_type", "timestamp"])
    op.create_index("idx_events_store_zone_time", "events", ["store_id", "zone_id", "timestamp"])

    op.create_table(
        "pos_transactions",
        sa.Column("order_id", sa.Text(), primary_key=True),
        sa.Column("store_id", sa.Text(), nullable=False),
        sa.Column("store_name", sa.Text(), nullable=True),
        sa.Column("city", sa.Text(), nullable=True),
        sa.Column("timestamp", sa.Text(), nullable=False),
        sa.Column("gmv", sa.Float(), server_default="0"),
    )
    op.create_index("idx_pos_store_time", "pos_transactions", ["store_id", "timestamp"])


def downgrade() -> None:
    op.drop_index("idx_pos_store_time", table_name="pos_transactions")
    op.drop_table("pos_transactions")
    op.drop_index("idx_events_store_zone_time", table_name="events")
    op.drop_index("idx_events_store_type_time", table_name="events")
    op.drop_table("events")
