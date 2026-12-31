"""Create auth RBAC, token, api_key, service_account, and audit_log tables.

Revision ID: 0002_auth_rbac_audit
Revises: 0001_init_schemas
Create Date: 2026-12-31 11:10:00+00:00
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002_auth_rbac_audit"
down_revision: str | Sequence[str] | None = "0001_init_schemas"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFAULT_PERMISSIONS: list[tuple[str, str]] = [
    ("platform:site:read", "View sites and site summaries"),
    ("platform:site:write", "Create, update, or delete sites"),
    ("platform:device:read", "View devices and device types"),
    ("platform:device:write", "Create, update, or delete devices and device types"),
    ("platform:telemetry:read", "Query latest and historical telemetry"),
    ("platform:control:send", "Send standard device commands"),
    ("platform:control:critical", "Send critical inverter/reboot commands"),
    ("platform:alarm:read", "View alarms and alarm rules"),
    ("platform:alarm:ack", "Acknowledge alarms"),
    ("platform:alarm:write", "Manage alarm rules"),
    ("platform:event:read", "View platform events"),
    ("platform:event:write", "Publish events and manage webhooks"),
    ("platform:solar:read", "View solar site summaries and energy"),
    ("netcam:camera:read", "View cameras and live playback tokens"),
    ("netcam:recording:read", "View camera recordings"),
    ("upimage:snapshot:read", "View camera intrusion snapshots"),
    ("platform:user:read", "View users"),
    ("platform:user:write", "Manage users"),
    ("platform:role:read", "View roles and permissions"),
    ("platform:role:write", "Manage roles and permissions"),
    ("platform:apikey:read", "View API keys"),
    ("platform:apikey:write", "Create and revoke API keys"),
    ("platform:service:read", "View registered services"),
    ("platform:service:write", "Manage registered services"),
    ("platform:audit:read", "View audit logs"),
]

ROLE_GRANTS: dict[str, list[str]] = {
    "viewer": [
        "platform:site:read",
        "platform:device:read",
        "platform:telemetry:read",
        "platform:alarm:read",
        "platform:event:read",
        "platform:solar:read",
        "netcam:camera:read",
        "netcam:recording:read",
        "upimage:snapshot:read",
    ],
    "operator": [
        "platform:site:read",
        "platform:device:read",
        "platform:telemetry:read",
        "platform:control:send",
        "platform:alarm:read",
        "platform:alarm:ack",
        "platform:event:read",
        "platform:solar:read",
        "netcam:camera:read",
        "netcam:recording:read",
        "upimage:snapshot:read",
    ],
    "engineer": [
        "platform:site:read",
        "platform:site:write",
        "platform:device:read",
        "platform:device:write",
        "platform:telemetry:read",
        "platform:control:send",
        "platform:control:critical",
        "platform:alarm:read",
        "platform:alarm:ack",
        "platform:alarm:write",
        "platform:event:read",
        "platform:event:write",
        "platform:solar:read",
        "netcam:camera:read",
        "netcam:recording:read",
        "upimage:snapshot:read",
    ],
    "admin": [code for code, _ in DEFAULT_PERMISSIONS],
}


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("username", sa.String(64), nullable=False, unique=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("full_name", sa.String(120), nullable=False, server_default=""),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_superuser", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="auth",
    )
    op.create_index("ix_auth_users_username", "users", ["username"], schema="auth")
    op.create_index("ix_auth_users_email", "users", ["email"], schema="auth")

    op.create_table(
        "roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(32), nullable=False, unique=True),
        sa.Column("description", sa.String(255), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema="auth",
    )

    op.create_table(
        "permissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(100), nullable=False, unique=True),
        sa.Column("description", sa.String(255), nullable=False, server_default=""),
        schema="auth",
    )

    op.create_table(
        "role_permissions",
        sa.Column(
            "role_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("auth.roles.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "permission_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("auth.permissions.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        schema="auth",
    )

    op.create_table(
        "user_roles",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("auth.users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "role_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("auth.roles.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        schema="auth",
    )

    op.create_table(
        "user_sites",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("auth.users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("site_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "site_id", name="uq_user_sites_user_site"),
        schema="auth",
    )

    op.create_table(
        "refresh_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("auth.users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("family_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_hash", sa.String(128), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replaced_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema="auth",
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"], schema="auth")
    op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"], schema="auth")

    op.create_table(
        "api_keys",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("key_prefix", sa.String(16), nullable=False),
        sa.Column("key_hash", sa.String(128), nullable=False, unique=True),
        sa.Column(
            "scopes",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("site_ids", postgresql.JSONB(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("auth.users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema="auth",
    )

    op.create_table(
        "service_accounts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(64), nullable=False, unique=True),
        sa.Column("service_name", sa.String(64), nullable=False),
        sa.Column("secret_hash", sa.String(255), nullable=False),
        sa.Column(
            "scopes",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema="auth",
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("actor_type", sa.String(32), nullable=False),
        sa.Column("actor_id", sa.String(64), nullable=False),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("resource_id", sa.String(128), nullable=False, server_default=""),
        sa.Column("site_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=False, server_default=""),
        sa.Column("user_agent", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "details",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema="auth",
    )
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"], schema="auth")
    op.create_index("ix_audit_logs_site_id", "audit_logs", ["site_id"], schema="auth")
    op.create_index(
        "ix_audit_logs_created_at_id", "audit_logs", ["created_at", "id"], schema="auth"
    )

    # Enforce append-only semantics on auth.audit_logs
    op.execute(
        "CREATE RULE audit_logs_no_update AS ON UPDATE TO auth.audit_logs DO INSTEAD NOTHING;"
    )
    op.execute(
        "CREATE RULE audit_logs_no_delete AS ON DELETE TO auth.audit_logs DO INSTEAD NOTHING;"
    )

    # Seed permissions and default roles
    perm_ids: dict[str, object] = {}
    perm_table = sa.table(
        "permissions",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("code", sa.String),
        sa.column("description", sa.String),
        schema="auth",
    )
    perm_rows = []
    for code, desc in DEFAULT_PERMISSIONS:
        pid = uuid4()
        perm_ids[code] = pid
        perm_rows.append({"id": pid, "code": code, "description": desc})
    op.bulk_insert(perm_table, perm_rows)

    role_table = sa.table(
        "roles",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("name", sa.String),
        sa.column("description", sa.String),
        sa.column("created_at", sa.DateTime(timezone=True)),
        schema="auth",
    )
    rp_table = sa.table(
        "role_permissions",
        sa.column("role_id", postgresql.UUID(as_uuid=True)),
        sa.column("permission_id", postgresql.UUID(as_uuid=True)),
        schema="auth",
    )
    role_rows = []
    rp_rows = []
    for role_name, perms in ROLE_GRANTS.items():
        rid = uuid4()
        role_rows.append(
            {
                "id": rid,
                "name": role_name,
                "description": f"Built-in {role_name} role",
                "created_at": datetime.now(UTC),
            }
        )
        for code in perms:
            rp_rows.append({"role_id": rid, "permission_id": perm_ids[code]})
    op.bulk_insert(role_table, role_rows)
    op.bulk_insert(rp_table, rp_rows)


def downgrade() -> None:
    op.execute("DROP RULE IF EXISTS audit_logs_no_delete ON auth.audit_logs;")
    op.execute("DROP RULE IF EXISTS audit_logs_no_update ON auth.audit_logs;")
    for table in (
        "audit_logs",
        "service_accounts",
        "api_keys",
        "refresh_tokens",
        "user_sites",
        "user_roles",
        "role_permissions",
        "permissions",
        "roles",
        "users",
    ):
        op.drop_table(table, schema="auth")
