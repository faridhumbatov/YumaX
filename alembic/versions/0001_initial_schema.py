"""Initial YumaX schema: carwashes, bays, service_options, queue_tickets, reviews, audit_logs.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-23 12:00:00
"""

from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "carwashes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("district", sa.String(length=60), nullable=False),
        sa.Column("address", sa.String(length=220), nullable=False),
        sa.Column("phone", sa.String(length=30), nullable=False),
        sa.Column("whatsapp", sa.String(length=30), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="OPEN"),
        sa.Column("manual_queue_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("manual_free_minutes", sa.Integer(), nullable=True),
        sa.Column("open_hours", sa.String(length=40), nullable=False, server_default="08:00 - 23:00"),
        sa.Column("notes", sa.String(length=250), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("manual_queue_count >= 0", name="ck_carwash_manual_queue_non_neg"),
    )
    op.create_index("ix_carwashes_id", "carwashes", ["id"])
    op.create_index("ix_carwashes_name", "carwashes", ["name"])
    op.create_index("ix_carwashes_district", "carwashes", ["district"])

    op.create_table(
        "bays",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "carwash_id",
            sa.Integer(),
            sa.ForeignKey("carwashes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("bay_number", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(length=60), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("carwash_id", "bay_number", name="uq_carwash_bay_number"),
    )
    op.create_index("ix_bays_id", "bays", ["id"])
    op.create_index("ix_bays_carwash_id", "bays", ["carwash_id"])

    op.create_table(
        "service_options",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "carwash_id",
            sa.Integer(),
            sa.ForeignKey("carwashes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("vehicle_type", sa.String(length=40), nullable=False),
        sa.Column("service_name", sa.String(length=80), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("price_azn", sa.Integer(), nullable=False),
        sa.CheckConstraint("duration_minutes > 0", name="ck_service_duration_pos"),
        sa.CheckConstraint("price_azn > 0", name="ck_service_price_pos"),
    )
    op.create_index("ix_service_options_id", "service_options", ["id"])
    op.create_index("ix_service_options_carwash_id", "service_options", ["carwash_id"])

    op.create_table(
        "queue_tickets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ticket_code", sa.String(length=20), nullable=False),
        sa.Column(
            "carwash_id",
            sa.Integer(),
            sa.ForeignKey("carwashes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "bay_id",
            sa.Integer(),
            sa.ForeignKey("bays.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "service_option_id",
            sa.Integer(),
            sa.ForeignKey("service_options.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("driver_name", sa.String(length=80), nullable=False),
        sa.Column("driver_phone", sa.String(length=30), nullable=False),
        sa.Column("plate_number", sa.String(length=24), nullable=False),
        sa.Column("vehicle_type", sa.String(length=40), nullable=False),
        sa.Column("service_name", sa.String(length=80), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("price_azn", sa.Integer(), nullable=False),
        sa.Column("slot_time", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="WAITING"),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("duration_minutes > 0", name="ck_ticket_duration_pos"),
        sa.CheckConstraint("price_azn > 0", name="ck_ticket_price_pos"),
    )
    op.create_index("ix_queue_tickets_id", "queue_tickets", ["id"])
    op.create_index("ix_queue_tickets_ticket_code", "queue_tickets", ["ticket_code"], unique=True)
    op.create_index("ix_queue_tickets_carwash_id", "queue_tickets", ["carwash_id"])
    op.create_index("ix_queue_tickets_bay_id", "queue_tickets", ["bay_id"])
    op.create_index("ix_queue_tickets_slot_time", "queue_tickets", ["slot_time"])
    op.create_index("ix_queue_tickets_status", "queue_tickets", ["status"])
    op.create_index(
        "uq_active_bay_slot",
        "queue_tickets",
        ["bay_id", "slot_time"],
        unique=True,
        sqlite_where=sa.text("status IN ('WAITING', 'WASHING')"),
    )

    op.create_table(
        "reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "carwash_id",
            sa.Integer(),
            sa.ForeignKey("carwashes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "ticket_id",
            sa.Integer(),
            sa.ForeignKey("queue_tickets.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("ticket_code", sa.String(length=20), nullable=False),
        sa.Column("author_name", sa.String(length=80), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("comment", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("rating >= 1 AND rating <= 5", name="ck_review_rating_range"),
    )
    op.create_index("ix_reviews_id", "reviews", ["id"])
    op.create_index("ix_reviews_carwash_id", "reviews", ["carwash_id"])
    op.create_index("ix_reviews_ticket_code", "reviews", ["ticket_code"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("event_type", sa.String(length=60), nullable=False),
        sa.Column("entity_type", sa.String(length=40), nullable=False),
        sa.Column("entity_id", sa.String(length=60), nullable=False),
        sa.Column("details_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_audit_logs_id", "audit_logs", ["id"])
    op.create_index("ix_audit_logs_event_type", "audit_logs", ["event_type"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("reviews")
    op.drop_table("queue_tickets")
    op.drop_table("service_options")
    op.drop_table("bays")
    op.drop_table("carwashes")
