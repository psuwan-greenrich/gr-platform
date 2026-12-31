from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=256)
    use_cookies: bool = False


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class RefreshRequest(BaseModel):
    refresh_token: str | None = None


class LogoutRequest(BaseModel):
    refresh_token: str | None = None


class MeResponse(BaseModel):
    id: str
    actor_type: str
    username: str
    roles: list[str]
    permissions: list[str]
    site_ids: list[str] | None
    is_superuser: bool


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: EmailStr
    full_name: str = Field(default="", max_length=120)
    password: str = Field(min_length=10, max_length=256)
    is_active: bool = True
    is_superuser: bool = False
    role_names: list[str] = Field(default_factory=lambda: ["viewer"])
    site_ids: list[UUID] = Field(default_factory=list)


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    full_name: str | None = Field(default=None, max_length=120)
    password: str | None = Field(default=None, min_length=10, max_length=256)
    is_active: bool | None = None
    is_superuser: bool | None = None
    role_names: list[str] | None = None
    site_ids: list[UUID] | None = None


class UserOut(BaseModel):
    id: UUID
    username: str
    email: str
    full_name: str
    is_active: bool
    is_superuser: bool
    roles: list[str]
    site_ids: list[UUID]
    created_at: datetime
    updated_at: datetime


class RoleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=32)
    description: str = Field(default="", max_length=255)
    permissions: list[str] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    description: str | None = Field(default=None, max_length=255)
    permissions: list[str] | None = None


class RoleOut(BaseModel):
    id: UUID
    name: str
    description: str
    permissions: list[str]
    created_at: datetime


class ApiKeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    scopes: list[str] = Field(default_factory=list)
    site_ids: list[UUID] | None = None
    expires_at: datetime | None = None


class ApiKeyOut(BaseModel):
    id: UUID
    name: str
    key_prefix: str
    scopes: list[str]
    site_ids: list[str] | None
    expires_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime


class ApiKeyCreatedOut(ApiKeyOut):
    raw_key: str


class AuditLogOut(BaseModel):
    id: UUID
    actor_type: str
    actor_id: str
    action: str
    resource_type: str
    resource_id: str
    site_id: UUID | None
    ip_address: str
    user_agent: str
    details: dict[str, Any]
    created_at: datetime
