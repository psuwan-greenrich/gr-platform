from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=256)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class VerifyCredentialsRequest(BaseModel):
    username: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=256)
    system_code: str | None = None


class VerifyCredentialsResponse(BaseModel):
    valid: bool
    user_id: UUID | None = None
    username: str = ""
    email: str = ""
    full_name: str = ""
    user_type: str = ""
    is_superuser: bool = False
    permissions: list[str] = Field(default_factory=list)
    site_keys: list[str] = Field(default_factory=list)


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: EmailStr
    full_name: str = Field(default="", max_length=120)
    password: str = Field(min_length=8, max_length=256)
    user_type: Literal["greenrich", "customer"] = "greenrich"
    customer_id: UUID | None = None
    job_title: str = Field(default="", max_length=100)
    is_active: bool = True
    is_superuser: bool = False


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    full_name: str | None = Field(default=None, max_length=120)
    password: str | None = Field(default=None, min_length=8, max_length=256)
    customer_id: UUID | None = None
    job_title: str | None = Field(default=None, max_length=100)
    is_active: bool | None = None
    is_superuser: bool | None = None


class UserOut(BaseModel):
    id: UUID
    username: str
    email: str
    full_name: str
    user_type: str
    customer_id: UUID | None
    customer_name: str | None
    job_title: str
    is_active: bool
    is_superuser: bool
    created_at: datetime


class SystemCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9_]+$")
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    service_url: str = Field(default="", max_length=255)
    is_active: bool = True


class SystemUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    service_url: str | None = Field(default=None, max_length=255)
    is_active: bool | None = None


class SystemOut(BaseModel):
    id: UUID
    code: str
    name: str
    description: str
    service_url: str
    is_active: bool
    created_at: datetime


class PermissionOut(BaseModel):
    id: UUID
    code: str
    system_code: str
    description: str


class RoleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9_]+$")
    scope: Literal["owner", "project", "both"] = "both"
    description: str = Field(default="", max_length=255)
    permissions: list[str] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    description: str | None = Field(default=None, max_length=255)
    permissions: list[str] | None = None


class RoleOut(BaseModel):
    id: UUID
    name: str
    scope: str
    description: str
    permissions: list[str]
    created_at: datetime


class OwnerSystemAssignmentIn(BaseModel):
    user_id: UUID
    system_id: UUID
    role_id: UUID
    granted_permissions: list[str] = Field(default_factory=list)
    denied_permissions: list[str] = Field(default_factory=list)


class OwnerSystemAssignmentOut(BaseModel):
    id: UUID
    user_id: UUID
    username: str
    full_name: str
    system_id: UUID
    system_code: str
    system_name: str
    role_id: UUID
    role_name: str
    granted_permissions: list[str]
    denied_permissions: list[str]
    effective_permissions: list[str]
    assigned_by: str
    created_at: datetime


class OwnerCustomerAssignmentIn(BaseModel):
    user_id: UUID
    customer_id: UUID
    role_id: UUID
    granted_permissions: list[str] = Field(default_factory=list)
    denied_permissions: list[str] = Field(default_factory=list)


class OwnerCustomerAssignmentOut(BaseModel):
    id: UUID
    user_id: UUID
    username: str
    full_name: str
    customer_id: UUID
    customer_code: str
    customer_name: str
    role_id: UUID
    role_name: str
    granted_permissions: list[str]
    denied_permissions: list[str]
    effective_permissions: list[str]
    assigned_by: str
    created_at: datetime


class CustomerCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=160)
    contact_email: str = Field(default="", max_length=255)
    contact_phone: str = Field(default="", max_length=64)
    is_active: bool = True


class CustomerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    contact_email: str | None = Field(default=None, max_length=255)
    contact_phone: str | None = Field(default=None, max_length=64)
    is_active: bool | None = None


class CustomerOut(BaseModel):
    id: UUID
    code: str
    name: str
    contact_email: str
    contact_phone: str
    is_active: bool
    created_at: datetime


class ProjectCreate(BaseModel):
    customer_id: UUID
    code: str = Field(min_length=2, max_length=64)
    site_key: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=160)
    location: str = Field(default="", max_length=200)
    system_codes: list[str] = Field(default_factory=list)
    is_active: bool = True


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    location: str | None = Field(default=None, max_length=200)
    system_codes: list[str] | None = None
    is_active: bool | None = None


class ProjectOut(BaseModel):
    id: UUID
    customer_id: UUID
    customer_name: str
    code: str
    site_key: str
    name: str
    location: str
    system_codes: list[str]
    is_active: bool
    created_at: datetime


class ProjectMemberIn(BaseModel):
    user_id: UUID
    role_id: UUID
    granted_permissions: list[str] = Field(default_factory=list)
    denied_permissions: list[str] = Field(default_factory=list)


class ProjectMemberOut(BaseModel):
    id: UUID
    project_id: UUID
    project_name: str
    project_code: str
    user_id: UUID
    username: str
    full_name: str
    user_type: str
    role_id: UUID
    role_name: str
    granted_permissions: list[str]
    denied_permissions: list[str]
    effective_permissions: list[str]
    assigned_by: str
    created_at: datetime


class AccessCheckRequest(BaseModel):
    user_id: UUID
    permission: str
    system_code: str | None = None
    customer_id: UUID | None = None
    project_id: UUID | None = None


class AccessCheckResponse(BaseModel):
    allowed: bool
    reason: str
    effective_permissions: list[str]


class AuditLogOut(BaseModel):
    id: UUID
    actor_username: str
    action: str
    target_type: str
    target_id: str
    details: dict[str, Any]
    created_at: datetime
