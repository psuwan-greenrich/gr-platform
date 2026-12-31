"""Create app.services registry table and seed netcam, notify, and upimage.

Revision ID: 0005_services_registry
Revises: 0004_commands_alarms_events
Create Date: 2026-12-31 11:46:00+00:00
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0005_services_registry"
down_revision: str | Sequence[str] | None = "0004_commands_alarms_events"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "services",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(64), nullable=False, unique=True),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("base_url", sa.String(500), nullable=False),
        sa.Column("health_path", sa.String(120), nullable=False, server_default="/health"),
        sa.Column("adapter", sa.String(64), nullable=False, server_default=""),
        sa.Column(
            "permissions",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "metadata",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="app",
    )
    op.create_index("ix_app_services_name", "services", ["name"], schema="app")

    now = datetime.now(UTC)
    svc_table = sa.table(
        "services",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("name", sa.String),
        sa.column("display_name", sa.String),
        sa.column("base_url", sa.String),
        sa.column("health_path", sa.String),
        sa.column("adapter", sa.String),
        sa.column("permissions", postgresql.JSONB),
        sa.column("is_enabled", sa.Boolean),
        sa.column("metadata", postgresql.JSONB),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
        schema="app",
    )
    op.bulk_insert(
        svc_table,
        [
            {
                "id": uuid4(),
                "name": "netcam",
                "display_name": "4G Surveillance Cameras",
                "base_url": "http://surv-backend:8000",
                "health_path": "/api/health",
                "adapter": "app.integrations.netcam",
                "permissions": ["netcam:camera:read", "netcam:recording:read"],
                "is_enabled": True,
                "metadata": {"auth": "session_cookie"},
                "created_at": now,
                "updated_at": now,
            },
            {
                "id": uuid4(),
                "name": "notify",
                "display_name": "Notification Dispatcher",
                "base_url": "http://dev-notify:4200",
                "health_path": "/healthz",
                "adapter": "app.integrations.notify",
                "permissions": ["platform:alarm:read"],
                "is_enabled": True,
                "metadata": {"auth": "x_api_key"},
                "created_at": now,
                "updated_at": now,
            },
            {
                "id": uuid4(),
                "name": "upimage",
                "display_name": "Camera FTP Snapshots",
                "base_url": "http://cam-ftp-viewer:8000",
                "health_path": "/api/images",
                "adapter": "app.integrations.upimage",
                "permissions": ["upimage:snapshot:read"],
                "is_enabled": True,
                "metadata": {"auth": "none"},
                "created_at": now,
                "updated_at": now,
            },
        ],
    )


def downgrade() -> None:
    op.drop_table("services", schema="app")
