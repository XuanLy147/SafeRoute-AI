"""Report life cycle (RESOLVED, confirmations), notifications, idempotent sending, account state."""

import sqlalchemy as sa
from alembic import op

revision = "0005_report_lifecycle"
down_revision = "0004_prediction_source"
branch_labels = None
depends_on = None

STATUS_COLUMNS = (("reports", "status"), ("review_logs", "from_status"), ("review_logs", "to_status"))


def upgrade():
    # PostgreSQL 12+ allows this inside a transaction as long as the value is not used in it.
    op.execute("ALTER TYPE report_status_enum ADD VALUE IF NOT EXISTS 'RESOLVED'")

    op.add_column("users", sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("users", sa.Column("reset_code_hash", sa.String(64), nullable=True))
    op.add_column("users", sa.Column("reset_code_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))

    op.add_column("reports", sa.Column("last_confirmed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("reports", sa.Column("client_request_id", sa.String(36), nullable=True))
    op.create_unique_constraint("uq_report_user_request", "reports", ["user_id", "client_request_id"])

    op.create_table(
        "report_condition_checks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("report_id", sa.Integer(), sa.ForeignKey("reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("report_id", "user_id", name="uq_condition_report_user"),
        sa.CheckConstraint("state IN ('STILL_THERE', 'FIXED')", name="ck_condition_state"),
    )
    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("report_id", sa.Integer(), sa.ForeignKey("reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("kind IN ('VERIFIED', 'REJECTED', 'RESOLVED')", name="ck_notification_kind"),
    )
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])


def downgrade():
    op.drop_index("ix_notifications_user_id", table_name="notifications")
    op.drop_table("notifications")
    op.drop_table("report_condition_checks")
    op.drop_constraint("uq_report_user_request", "reports", type_="unique")
    op.drop_column("reports", "client_request_id")
    op.drop_column("reports", "last_confirmed_at")
    for column in ("deleted_at", "reset_code_expires_at", "reset_code_hash", "token_version"):
        op.drop_column("users", column)

    # PostgreSQL cannot drop an enum value: rebuild the type. A resolved hazard was a
    # verified one, so it returns to VERIFIED; its audit row keeps the written reason.
    op.execute("ALTER TYPE report_status_enum RENAME TO report_status_enum_old")
    op.execute("CREATE TYPE report_status_enum AS ENUM ('PENDING_VERIFICATION', 'VERIFIED', 'REJECTED')")
    for table, column in STATUS_COLUMNS:
        op.execute(
            f"ALTER TABLE {table} ALTER COLUMN {column} TYPE report_status_enum USING "
            f"(CASE {column}::text WHEN 'RESOLVED' THEN 'VERIFIED' ELSE {column}::text END)::report_status_enum"
        )
    op.execute("DROP TYPE report_status_enum_old")
