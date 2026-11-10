"""Store run provenance metadata."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001_run_manifests"
down_revision: str | None = None
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "run_manifests",
        sa.Column("run_id", sa.String(length=128), primary_key=True),
        sa.Column("model", sa.String(length=256), nullable=False),
        sa.Column("prompt_versions", sa.JSON(), nullable=False),
        sa.Column("params", sa.JSON(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("config_hash", sa.String(length=64), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("run_manifests")
