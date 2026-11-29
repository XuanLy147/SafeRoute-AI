"""Record who produced each AI prediction: the client (user-confirmed) or the server.

Existing rows were all sent by the Android client, so they become CLIENT.
"""

from alembic import op
import sqlalchemy as sa

revision = "0004_prediction_source"
down_revision = "0003_role_audit"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "ai_predictions",
        sa.Column("source", sa.String(length=20), nullable=False, server_default="CLIENT"),
    )
    op.create_check_constraint("ck_ai_predictions_source", "ai_predictions", "source IN ('CLIENT', 'SERVER')")


def downgrade():
    op.drop_constraint("ck_ai_predictions_source", "ai_predictions", type_="check")
    op.drop_column("ai_predictions", "source")
