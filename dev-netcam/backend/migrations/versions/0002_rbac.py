"""users, roles and per-camera assignments"""
from pathlib import Path

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    sql = (Path(__file__).resolve().parent.parent / "rbac.sql").read_text()
    # asyncpg runs one statement per call.
    for statement in sql.split(";\n"):
        if statement.strip():
            op.execute(statement)


def downgrade() -> None:
    for table in ("user_cameras", "role_permissions", "permissions", "roles", "users"):
        op.drop_table(table)
