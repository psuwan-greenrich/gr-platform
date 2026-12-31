from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.modules.auth.audit import record_audit_log
from app.modules.auth.deps import Principal, require_permission
from app.modules.services.models import ServiceEntry

router = APIRouter(prefix="/services", tags=["services"])


class ServiceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9_-]+$")
    display_name: str = Field(min_length=1, max_length=120)
    base_url: str = Field(min_length=1, max_length=500)
    health_path: str = Field(default="/health", max_length=120)
    adapter: str = Field(default="", max_length=64)
    permissions: list[str] = Field(default_factory=list)
    is_enabled: bool = True
    metadata: dict[str, Any] = Field(default_factory=dict)


class ServiceUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    base_url: str | None = Field(default=None, min_length=1, max_length=500)
    health_path: str | None = Field(default=None, max_length=120)
    adapter: str | None = Field(default=None, max_length=64)
    permissions: list[str] | None = None
    is_enabled: bool | None = None
    metadata: dict[str, Any] | None = None


class ServiceOut(BaseModel):
    id: UUID
    name: str
    display_name: str
    base_url: str
    health_path: str
    adapter: str
    permissions: list[str]
    is_enabled: bool
    metadata: dict[str, Any]
    created_at: datetime
    updated_at: datetime


def _svc_out(s: ServiceEntry) -> ServiceOut:
    return ServiceOut(
        id=s.id,
        name=s.name,
        display_name=s.display_name,
        base_url=s.base_url,
        health_path=s.health_path,
        adapter=s.adapter,
        permissions=s.permissions,
        is_enabled=s.is_enabled,
        metadata=s.metadata_json,
        created_at=s.created_at,
        updated_at=s.updated_at,
    )


@router.get("", response_model=list[ServiceOut])
async def list_services(
    _: Principal = Depends(require_permission("platform:service:read")),
    db: AsyncSession = Depends(get_db),
) -> list[ServiceOut]:
    rows = list(await db.scalars(select(ServiceEntry).order_by(ServiceEntry.name)))
    return [_svc_out(s) for s in rows]


@router.post("", response_model=ServiceOut, status_code=201)
async def create_service(
    body: ServiceCreate,
    request: Request,
    principal: Principal = Depends(require_permission("platform:service:write")),
    db: AsyncSession = Depends(get_db),
) -> ServiceOut:
    if await db.scalar(select(ServiceEntry).where(ServiceEntry.name == body.name)) is not None:
        raise HTTPException(status_code=409, detail="Service name already exists")
    svc = ServiceEntry(
        name=body.name,
        display_name=body.display_name,
        base_url=body.base_url,
        health_path=body.health_path,
        adapter=body.adapter,
        permissions=body.permissions,
        is_enabled=body.is_enabled,
        metadata_json=body.metadata,
    )
    db.add(svc)
    await db.flush()
    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="admin.service_created",
        resource_type="service",
        resource_id=str(svc.id),
        request=request,
        details={"name": svc.name, "base_url": svc.base_url},
    )
    await db.commit()
    await db.refresh(svc)
    return _svc_out(svc)


@router.patch("/{service_id}", response_model=ServiceOut)
async def update_service(
    service_id: UUID,
    body: ServiceUpdate,
    request: Request,
    principal: Principal = Depends(require_permission("platform:service:write")),
    db: AsyncSession = Depends(get_db),
) -> ServiceOut:
    svc = await db.get(ServiceEntry, service_id)
    if svc is None:
        raise HTTPException(status_code=404, detail="Service not found")
    for field in (
        "display_name",
        "base_url",
        "health_path",
        "adapter",
        "permissions",
        "is_enabled",
    ):
        val = getattr(body, field)
        if val is not None:
            setattr(svc, field, val)
    if body.metadata is not None:
        svc.metadata_json = body.metadata

    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="admin.service_updated",
        resource_type="service",
        resource_id=str(svc.id),
        request=request,
    )
    await db.commit()
    await db.refresh(svc)
    return _svc_out(svc)


@router.delete("/{service_id}", status_code=204)
async def delete_service(
    service_id: UUID,
    request: Request,
    principal: Principal = Depends(require_permission("platform:service:write")),
    db: AsyncSession = Depends(get_db),
) -> None:
    svc = await db.get(ServiceEntry, service_id)
    if svc is None:
        raise HTTPException(status_code=404, detail="Service not found")
    await db.delete(svc)
    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="admin.service_deleted",
        resource_type="service",
        resource_id=str(service_id),
        request=request,
    )
    await db.commit()
