"""Email addresses are stored in lower case, so letter case cannot make a second account."""

import sqlalchemy as sa
from alembic import op

revision = "0006_email_lowercase"
down_revision = "0005_report_lifecycle"
branch_labels = None
depends_on = None


def upgrade():
    clashes = op.get_bind().execute(sa.text(
        "SELECT string_agg(id::text, ', ' ORDER BY id) FROM users GROUP BY lower(email) HAVING count(*) > 1"
    )).scalars().all()
    if clashes:
        # Merging or deleting accounts is a decision for a person.
        raise RuntimeError(
            "Accounts whose emails differ only in letter case, by user id: " + "; ".join(clashes)
            + ". Nothing was changed. Change or delete one account of each group, then migrate again."
        )
    op.execute("UPDATE users SET email = lower(email) WHERE email <> lower(email)")
    op.create_check_constraint("ck_users_email_lowercase", "users", "email = lower(email)")


def downgrade():
    op.drop_constraint("ck_users_email_lowercase", "users", type_="check")
