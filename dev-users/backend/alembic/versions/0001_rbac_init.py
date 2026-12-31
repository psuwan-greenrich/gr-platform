"""Create rbac schema, systems, roles, permissions, customers, projects, and memberships.

Revision ID: 0001_rbac_init
Revises:
Create Date: 2026-12-31 12:15:00+00:00
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import uuid4

import sqlalchemy as sa
from argon2 import PasswordHasher
from sqlalchemy.dialects import postgresql

from alembic import op
from app.config import get_settings

revision: str = "0001_rbac_init"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SYSTEMS = [
    ("platform", "GreenRich Platform Core", "Core IIoT platform, sites, and RBAC", "http://dev-backend:8000"),
    ("solar_pump", "Solar Pump Inverter IIoT", "Telemetry, energy analytics, and inverter control", "http://dev-backend:8000"),
    ("netcam", "4G Surveillance Cameras", "Live streams, recordings, and MediaMTX playback", "http://surv-backend:8000"),
    ("notify", "Alert & Notification Hub", "Incident routing to Telegram, LINE, Email, Webhooks", "http://dev-notify:4200"),
    ("upimage", "FTP Intrusion Snapshots", "Camera FTP image viewer and intrusion alerts", "http://cam-ftp-viewer:8000"),
]

PERMISSIONS = [
    ("platform:user:read", "platform", "View users and RBAC assignments"),
    ("platform:user:write", "platform", "Create, update, and assign users and roles"),
    ("platform:customer:read", "platform", "View customer organizations and projects"),
    ("platform:customer:write", "platform", "Manage customers, projects, and project RBAC"),
    ("platform:audit:read", "platform", "View RBAC audit logs"),
    ("solar_pump:telemetry:read", "solar_pump", "View solar pump telemetry and energy"),
    ("solar_pump:control:send", "solar_pump", "Send standard inverter commands"),
    ("solar_pump:control:critical", "solar_pump", "Send critical inverter/reboot commands"),
    ("solar_pump:alarm:ack", "solar_pump", "Acknowledge solar pump alarms"),
    ("netcam:camera:read", "netcam", "View cameras and live video"),
    ("netcam:recording:read", "netcam", "View and download camera recordings"),
    ("netcam:camera:write", "netcam", "Configure cameras and retention"),
    ("notify:alert:read", "notify", "View notification incidents and channels"),
    ("notify:alert:ack", "notify", "Acknowledge notification incidents"),
    ("notify:channel:write", "notify", "Manage notification routing and channels"),
    ("upimage:snapshot:read", "upimage", "View intrusion snapshots"),
]

ROLES = {
    "thanos": (
        "both",
        "Highest Level (Thanos) — unrestricted access to view and manage everything",
        [p[0] for p in PERMISSIONS],
    ),
    "owner_admin": (
        "owner",
        "GreenRich Owner Administrator — full control over assigned systems and RBAC",
        [p[0] for p in PERMISSIONS],
    ),
    "owner_engineer": (
        "owner",
        "GreenRich Owner Engineer — configure systems, critical control, and support projects",
        [
            "platform:user:read",
            "platform:customer:read",
            "solar_pump:telemetry:read",
            "solar_pump:control:send",
            "solar_pump:control:critical",
            "solar_pump:alarm:ack",
            "netcam:camera:read",
            "netcam:recording:read",
            "netcam:camera:write",
            "notify:alert:read",
            "notify:alert:ack",
            "upimage:snapshot:read",
        ],
    ),
    "owner_operator": (
        "owner",
        "GreenRich Owner Operator — monitor systems, ack alarms, standard control",
        [
            "platform:customer:read",
            "solar_pump:telemetry:read",
            "solar_pump:control:send",
            "solar_pump:alarm:ack",
            "netcam:camera:read",
            "netcam:recording:read",
            "notify:alert:read",
            "notify:alert:ack",
            "upimage:snapshot:read",
        ],
    ),
    "owner_viewer": (
        "owner",
        "GreenRich Owner Viewer — read-only monitoring across assigned systems",
        [
            "solar_pump:telemetry:read",
            "netcam:camera:read",
            "netcam:recording:read",
            "notify:alert:read",
            "upimage:snapshot:read",
        ],
    ),
    "project_admin": (
        "project",
        "Customer Project Admin — manage project users, controls, and cameras",
        [
            "platform:customer:read",
            "solar_pump:telemetry:read",
            "solar_pump:control:send",
            "solar_pump:alarm:ack",
            "netcam:camera:read",
            "netcam:recording:read",
            "notify:alert:read",
            "notify:alert:ack",
            "upimage:snapshot:read",
        ],
    ),
    "project_operator": (
        "project",
        "Customer Project Operator — operate pumps, ack alarms, view cameras",
        [
            "solar_pump:telemetry:read",
            "solar_pump:control:send",
            "solar_pump:alarm:ack",
            "netcam:camera:read",
            "notify:alert:read",
            "notify:alert:ack",
            "upimage:snapshot:read",
        ],
    ),
    "project_viewer": (
        "project",
        "Customer Project Viewer — read-only dashboard and camera access for the project",
        [
            "solar_pump:telemetry:read",
            "netcam:camera:read",
            "notify:alert:read",
            "upimage:snapshot:read",
        ],
    ),
}


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS rbac")

    op.create_table(
        "customers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(64), nullable=False, unique=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("contact_email", sa.String(255), nullable=False, server_default=""),
        sa.Column("contact_phone", sa.String(64), nullable=False, server_default=""),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="rbac",
    )

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("username", sa.String(64), nullable=False, unique=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("full_name", sa.String(120), nullable=False, server_default=""),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("user_type", sa.String(16), nullable=False, server_default="greenrich"),
        sa.Column(
            "customer_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rbac.customers.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("job_title", sa.String(100), nullable=False, server_default=""),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_superuser", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="rbac",
    )

    op.create_table(
        "systems",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(64), nullable=False, unique=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.String(500), nullable=False, server_default=""),
        sa.Column("service_url", sa.String(255), nullable=False, server_default=""),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema="rbac",
    )

    op.create_table(
        "permissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(100), nullable=False, unique=True),
        sa.Column("system_code", sa.String(64), nullable=False),
        sa.Column("description", sa.String(255), nullable=False, server_default=""),
        schema="rbac",
    )

    op.create_table(
        "roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(64), nullable=False, unique=True),
        sa.Column("scope", sa.String(16), nullable=False, server_default="both"),
        sa.Column("description", sa.String(255), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema="rbac",
    )

    op.create_table(
        "role_permissions",
        sa.Column(
            "role_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rbac.roles.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "permission_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rbac.permissions.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        schema="rbac",
    )

    op.create_table(
        "owner_system_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rbac.users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "system_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rbac.systems.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "role_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rbac.roles.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "granted_permissions",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "denied_permissions",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("assigned_by", sa.String(64), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "system_id", name="uq_owner_sys_user_system"),
        schema="rbac",
    )

    op.create_table(
        "owner_customer_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rbac.users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "customer_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rbac.customers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "role_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rbac.roles.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "granted_permissions",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "denied_permissions",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("assigned_by", sa.String(64), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "customer_id", name="uq_owner_cust_user_customer"),
        schema="rbac",
    )

    op.create_table(
        "projects",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "customer_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rbac.customers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("site_key", sa.String(64), nullable=False, unique=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("location", sa.String(200), nullable=False, server_default=""),
        sa.Column(
            "system_codes",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("customer_id", "code", name="uq_projects_customer_code"),
        schema="rbac",
    )

    op.create_table(
        "project_memberships",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "project_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rbac.projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rbac.users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "role_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rbac.roles.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "granted_permissions",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "denied_permissions",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("assigned_by", sa.String(64), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("project_id", "user_id", name="uq_project_memberships_proj_user"),
        schema="rbac",
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("actor_username", sa.String(64), nullable=False),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("target_type", sa.String(64), nullable=False),
        sa.Column("target_id", sa.String(128), nullable=False, server_default=""),
        sa.Column(
            "details",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema="rbac",
    )

    now = datetime.now(UTC)

    sys_table = sa.table(
        "systems",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("code", sa.String),
        sa.column("name", sa.String),
        sa.column("description", sa.String),
        sa.column("service_url", sa.String),
        sa.column("is_active", sa.Boolean),
        sa.column("created_at", sa.DateTime(timezone=True)),
        schema="rbac",
    )
    op.bulk_insert(
        sys_table,
        [
            {
                "id": uuid4(),
                "code": code,
                "name": name,
                "description": desc,
                "service_url": url,
                "is_active": True,
                "created_at": now,
            }
            for code, name, desc, url in SYSTEMS
        ],
    )

    perm_table = sa.table(
        "permissions",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("code", sa.String),
        sa.column("system_code", sa.String),
        sa.column("description", sa.String),
        schema="rbac",
    )
    perm_ids: dict[str, object] = {}
    perm_rows = []
    for code, sys_code, desc in PERMISSIONS:
        pid = uuid4()
        perm_ids[code] = pid
        perm_rows.append(
            {"id": pid, "code": code, "system_code": sys_code, "description": desc}
        )
    op.bulk_insert(perm_table, perm_rows)

    role_table = sa.table(
        "roles",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("name", sa.String),
        sa.column("scope", sa.String),
        sa.column("description", sa.String),
        sa.column("created_at", sa.DateTime(timezone=True)),
        schema="rbac",
    )
    rp_table = sa.table(
        "role_permissions",
        sa.column("role_id", postgresql.UUID(as_uuid=True)),
        sa.column("permission_id", postgresql.UUID(as_uuid=True)),
        schema="rbac",
    )
    role_rows = []
    rp_rows = []
    for rname, (scope, desc, perms) in ROLES.items():
        rid = uuid4()
        role_rows.append(
            {
                "id": rid,
                "name": rname,
                "scope": scope,
                "description": desc,
                "created_at": now,
            }
        )
        for pcode in perms:
            rp_rows.append({"role_id": rid, "permission_id": perm_ids[pcode]})
    op.bulk_insert(role_table, role_rows)
    op.bulk_insert(rp_table, rp_rows)

    # Seed bootstrap GreenRich superuser
    settings = get_settings()
    ph = PasswordHasher()
    user_table = sa.table(
        "users",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("username", sa.String),
        sa.column("email", sa.String),
        sa.column("full_name", sa.String),
        sa.column("password_hash", sa.String),
        sa.column("user_type", sa.String),
        sa.column("customer_id", postgresql.UUID(as_uuid=True)),
        sa.column("job_title", sa.String),
        sa.column("is_active", sa.Boolean),
        sa.column("is_superuser", sa.Boolean),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
        schema="rbac",
    )
    op.bulk_insert(
        user_table,
        [
            {
                "id": uuid4(),
                "username": settings.bootstrap_admin_username.lower(),
                "email": settings.bootstrap_admin_email.lower(),
                "full_name": "Thanos (Platform Supreme Owner)",
                "password_hash": ph.hash(settings.bootstrap_admin_password),
                "user_type": "greenrich",
                "customer_id": None,
                "job_title": "Thanos",
                "is_active": True,
                "is_superuser": True,
                "created_at": now,
                "updated_at": now,
            }
        ],
    )


def downgrade() -> None:
    op.drop_schema("rbac", cascade=True) if hasattr(op, "drop_schema") else op.execute(
        "DROP SCHEMA IF EXISTS rbac CASCADE"
    )
