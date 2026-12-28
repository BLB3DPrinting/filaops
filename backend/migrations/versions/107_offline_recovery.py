"""Offline recovery enrollment and session invalidation."""
from alembic import op
import sqlalchemy as sa

revision = "107"
down_revision = "106"
branch_labels = None
depends_on = None


def upgrade():
    present = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("users")}
    for name, kind in (
        ("recovery_digest", sa.String(64)),
        ("recovery_expires_at", sa.DateTime()),
        ("session_epoch", sa.String(32)),
        ("offline_recovered_at", sa.DateTime()),
    ):
        if name not in present:
            op.add_column("users", sa.Column(name, kind, nullable=True))


def downgrade():
    for name in ("offline_recovered_at", "session_epoch", "recovery_expires_at", "recovery_digest"):
        op.drop_column("users", name)
