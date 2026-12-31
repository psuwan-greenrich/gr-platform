from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utc_now() -> datetime:
    return datetime.now(UTC)


class Customer(Base):
    """Customer organization (Part 2: The Customers)."""

    __tablename__ = "customers"
    __table_args__ = {"schema": "rbac"}

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160))
    contact_email: Mapped[str] = mapped_column(String(255), default="")
    contact_phone: Mapped[str] = mapped_column(String(64), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    projects: Mapped[list["Project"]] = relationship(
        back_populates="customer",
        cascade="all, delete-orphan",
    )


class User(Base):
    """Platform user belonging either to 'greenrich' (owner) or 'customer'."""

    __tablename__ = "users"
    __table_args__ = {"schema": "rbac"}

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    user_type: Mapped[str] = mapped_column(
        String(16), default="greenrich", index=True
    )  # greenrich | customer
    customer_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("rbac.customers.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    job_title: Mapped[str] = mapped_column(String(100), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    customer: Mapped["Customer | None"] = relationship(lazy="selectin")


class ProductSystem(Base):
    """GreenRich product/system managed by GreenRich owner staff."""

    __tablename__ = "systems"
    __table_args__ = {"schema": "rbac"}

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(500), default="")
    service_url: Mapped[str] = mapped_column(String(255), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Permission(Base):
    """Atomic permission in <system>:<resource>:<action> format."""

    __tablename__ = "permissions"
    __table_args__ = {"schema": "rbac"}

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    system_code: Mapped[str] = mapped_column(String(64), index=True)
    description: Mapped[str] = mapped_column(String(255), default="")


class Role(Base):
    """RBAC Role scoped to 'owner', 'project', or 'both'."""

    __tablename__ = "roles"
    __table_args__ = {"schema": "rbac"}

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    scope: Mapped[str] = mapped_column(String(16), default="both")  # owner | project | both
    description: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    permissions: Mapped[list["Permission"]] = relationship(
        secondary="rbac.role_permissions",
        lazy="selectin",
    )


class RolePermission(Base):
    __tablename__ = "role_permissions"
    __table_args__ = {"schema": "rbac"}

    role_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("rbac.roles.id", ondelete="CASCADE"),
        primary_key=True,
    )
    permission_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("rbac.permissions.id", ondelete="CASCADE"),
        primary_key=True,
    )


class OwnerSystemAssignment(Base):
    """Part 1 RBAC: Assigns a GreenRich owner user to a Product/System with a Role."""

    __tablename__ = "owner_system_assignments"
    __table_args__ = (
        UniqueConstraint("user_id", "system_id", name="uq_owner_sys_user_system"),
        {"schema": "rbac"},
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("rbac.users.id", ondelete="CASCADE"),
        index=True,
    )
    system_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("rbac.systems.id", ondelete="CASCADE"),
        index=True,
    )
    role_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("rbac.roles.id", ondelete="RESTRICT"),
    )
    granted_permissions: Mapped[list[str]] = mapped_column(JSONB, default=list)
    denied_permissions: Mapped[list[str]] = mapped_column(JSONB, default=list)
    assigned_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    user: Mapped["User"] = relationship(lazy="selectin")
    system: Mapped["ProductSystem"] = relationship(lazy="selectin")
    role: Mapped["Role"] = relationship(lazy="selectin")


class OwnerCustomerAssignment(Base):
    """Part 1 RBAC: Assigns a GreenRich owner user to take care of a Customer."""

    __tablename__ = "owner_customer_assignments"
    __table_args__ = (
        UniqueConstraint("user_id", "customer_id", name="uq_owner_cust_user_customer"),
        {"schema": "rbac"},
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("rbac.users.id", ondelete="CASCADE"),
        index=True,
    )
    customer_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("rbac.customers.id", ondelete="CASCADE"),
        index=True,
    )
    role_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("rbac.roles.id", ondelete="RESTRICT"),
    )
    granted_permissions: Mapped[list[str]] = mapped_column(JSONB, default=list)
    denied_permissions: Mapped[list[str]] = mapped_column(JSONB, default=list)
    assigned_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    user: Mapped["User"] = relationship(lazy="selectin")
    customer: Mapped["Customer"] = relationship(lazy="selectin")
    role: Mapped["Role"] = relationship(lazy="selectin")


class Project(Base):
    """Customer project; each project has its own independent RBAC memberships."""

    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint("customer_id", "code", name="uq_projects_customer_code"),
        {"schema": "rbac"},
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    customer_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("rbac.customers.id", ondelete="CASCADE"),
        index=True,
    )
    code: Mapped[str] = mapped_column(String(64), index=True)
    site_key: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160))
    location: Mapped[str] = mapped_column(String(200), default="")
    system_codes: Mapped[list[str]] = mapped_column(JSONB, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    customer: Mapped["Customer"] = relationship(back_populates="projects", lazy="selectin")


class ProjectMembership(Base):
    """Part 2 RBAC: Per-project RBAC assignment for customer (or owner support) users."""

    __tablename__ = "project_memberships"
    __table_args__ = (
        UniqueConstraint("project_id", "user_id", name="uq_project_memberships_proj_user"),
        {"schema": "rbac"},
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("rbac.projects.id", ondelete="CASCADE"),
        index=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("rbac.users.id", ondelete="CASCADE"),
        index=True,
    )
    role_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("rbac.roles.id", ondelete="RESTRICT"),
    )
    granted_permissions: Mapped[list[str]] = mapped_column(JSONB, default=list)
    denied_permissions: Mapped[list[str]] = mapped_column(JSONB, default=list)
    assigned_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    project: Mapped["Project"] = relationship(lazy="selectin")
    user: Mapped["User"] = relationship(lazy="selectin")
    role: Mapped["Role"] = relationship(lazy="selectin")


class AuditLog(Base):
    """Append-only RBAC audit trail."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_rbac_audit_created", "created_at", "id"),
        {"schema": "rbac"},
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    actor_username: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(100), index=True)
    target_type: Mapped[str] = mapped_column(String(64))
    target_id: Mapped[str] = mapped_column(String(128), default="")
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
