"""Create auth and app schemas.

Revision ID: 0001_init_schemas
Revises:
Create Date: 2026-12-31 11:00:00+00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001_init_schemas"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS auth")
    op.execute("CREATE SCHEMA IF NOT EXISTS app")


def downgrade() -> None:
    op.execute("DROP SCHEMA IF EXISTS auth CASCADE")
    op.execute("DROP SCHEMA IF EXISTS app CASCADE")
