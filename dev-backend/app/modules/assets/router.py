from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.pagination import CursorPage, decode_cursor, encode_cursor
from app.modules.assets.models import Device, DeviceStatus, DeviceType, MetricDefinition, Site
from app.modules.assets.schemas import (
    DeviceCreate,
    DeviceOut,
    DeviceTypeCreate,
    DeviceTypeOut,
    DeviceTypeUpdate,
    DeviceUpdate,
    MetricDefinitionCreate,
    MetricDefinitionOut,
    MetricDefinitionUpdate,
    SiteCreate,
    SiteOut,
    SiteUpdate,
)
from app.modules.auth.audit import record_audit_log
from app.modules.auth.deps import Principal, require_permission, require_site_access

router = APIRouter(tags=["assets"])


def _site_out(site: Site) -> SiteOut:
    return SiteOut(
        id=site.id,
        code=site.code,
        site_key=site.site_key,
        name=site.name,
        site_type=site.site_type,
        capacity_kw=site.capacity_kw,
        country=site.country,
        region=site.region,
        province=site.province,
        district=site.district,
        subdistrict=site.subdistrict,
        lat=site.lat,
        lng=site.lng,
        timezone=site.timezone,
        metadata=site.metadata_json,
        created_at=site.created_at,
        updated_at=site.updated_at,
    )


def _device_type_out(dt: DeviceType) -> DeviceTypeOut:
    return DeviceTypeOut(
        id=dt.id,
        code=dt.code,
        name=dt.name,
        category=dt.category,
        description=dt.description,
        allowed_commands=dt.allowed_commands,
        created_at=dt.created_at,
        updated_at=dt.updated_at,
    )


def _device_out(device: Device) -> DeviceOut:
    status_row = device.status_row
    return DeviceOut(
        id=device.id,
        site_id=device.site_id,
        device_type_id=device.device_type_id,
        device_key=device.device_key,
        name=device.name,
        mqtt_topic=device.mqtt_topic,
        serial_number=device.serial_number,
        firmware=device.firmware,
        is_enabled=device.is_enabled,
        status=status_row.status if status_row else "OFFLINE",
        last_seen_at=status_row.last_seen_at if status_row else None,
        metadata=device.metadata_json,
        created_at=device.created_at,
        updated_at=device.updated_at,
    )


def _metric_out(m: MetricDefinition) -> MetricDefinitionOut:
    return MetricDefinitionOut(
        id=m.id,
        device_type_id=m.device_type_id,
        key=m.key,
        column_name=m.column_name,
        label=m.label,
        unit=m.unit,
        min_value=m.min_value,
        max_value=m.max_value,
        warn_threshold=m.warn_threshold,
        crit_threshold=m.crit_threshold,
        digits=m.digits,
        created_at=m.created_at,
    )


# ---------- Sites ----------
@router.get("/sites", response_model=CursorPage[SiteOut])
async def list_sites(
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    principal: Principal = Depends(require_permission("platform:site:read")),
    db: AsyncSession = Depends(get_db),
) -> CursorPage[SiteOut]:
    stmt = select(Site).order_by(Site.created_at.desc(), Site.id.desc())
    if not principal.is_superuser and principal.site_ids is not None:
        stmt = stmt.where(Site.id.in_(list(principal.site_ids)))
    if cursor:
        ts, cid = decode_cursor(cursor)
        stmt = stmt.where(or_(Site.created_at < ts, and_(Site.created_at == ts, Site.id < cid)))
    rows = list(await db.scalars(stmt.limit(limit + 1)))
    has_more = len(rows) > limit
    items = rows[:limit]
    next_cursor = encode_cursor(items[-1].created_at, items[-1].id) if has_more and items else None
    return CursorPage(
        items=[_site_out(s) for s in items],
        next_cursor=next_cursor,
        has_more=has_more,
    )


@router.get("/sites/{site_id}", response_model=SiteOut)
async def get_site(
    site_id: UUID,
    principal: Principal = Depends(require_permission("platform:site:read")),
    db: AsyncSession = Depends(get_db),
) -> SiteOut:
    require_site_access(principal, site_id)
    site = await db.get(Site, site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found")
    return _site_out(site)


@router.post("/sites", response_model=SiteOut, status_code=201)
async def create_site(
    body: SiteCreate,
    request: Request,
    principal: Principal = Depends(require_permission("platform:site:write")),
    db: AsyncSession = Depends(get_db),
) -> SiteOut:
    existing = await db.scalar(
        select(Site).where((Site.code == body.code) | (Site.site_key == body.site_key))
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="Site code or site_key already exists")

    site = Site(
        code=body.code,
        site_key=body.site_key,
        name=body.name,
        site_type=body.site_type,
        capacity_kw=body.capacity_kw,
        country=body.country,
        region=body.region,
        province=body.province,
        district=body.district,
        subdistrict=body.subdistrict,
        lat=body.lat,
        lng=body.lng,
        timezone=body.timezone,
        metadata_json=body.metadata,
    )
    db.add(site)
    await db.flush()
    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="asset.site_created",
        resource_type="site",
        resource_id=str(site.id),
        site_id=site.id,
        request=request,
        details={"code": site.code, "site_key": site.site_key},
    )
    await db.commit()
    await db.refresh(site)
    return _site_out(site)


@router.patch("/sites/{site_id}", response_model=SiteOut)
async def update_site(
    site_id: UUID,
    body: SiteUpdate,
    request: Request,
    principal: Principal = Depends(require_permission("platform:site:write")),
    db: AsyncSession = Depends(get_db),
) -> SiteOut:
    require_site_access(principal, site_id)
    site = await db.get(Site, site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found")

    for field in (
        "name",
        "site_type",
        "capacity_kw",
        "country",
        "region",
        "province",
        "district",
        "subdistrict",
        "lat",
        "lng",
        "timezone",
    ):
        val = getattr(body, field)
        if val is not None:
            setattr(site, field, val)
    if body.metadata is not None:
        site.metadata_json = body.metadata

    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="asset.site_updated",
        resource_type="site",
        resource_id=str(site.id),
        site_id=site.id,
        request=request,
    )
    await db.commit()
    await db.refresh(site)
    return _site_out(site)


@router.delete("/sites/{site_id}", status_code=204)
async def delete_site(
    site_id: UUID,
    request: Request,
    principal: Principal = Depends(require_permission("platform:site:write")),
    db: AsyncSession = Depends(get_db),
) -> None:
    require_site_access(principal, site_id)
    site = await db.get(Site, site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found")
    await db.delete(site)
    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="asset.site_deleted",
        resource_type="site",
        resource_id=str(site_id),
        site_id=site_id,
        request=request,
    )
    await db.commit()


# ---------- Device Types ----------
@router.get("/device-types", response_model=list[DeviceTypeOut])
async def list_device_types(
    _: Principal = Depends(require_permission("platform:device:read")),
    db: AsyncSession = Depends(get_db),
) -> list[DeviceTypeOut]:
    rows = list(await db.scalars(select(DeviceType).order_by(DeviceType.code)))
    return [_device_type_out(dt) for dt in rows]


@router.post("/device-types", response_model=DeviceTypeOut, status_code=201)
async def create_device_type(
    body: DeviceTypeCreate,
    principal: Principal = Depends(require_permission("platform:device:write")),
    db: AsyncSession = Depends(get_db),
) -> DeviceTypeOut:
    if await db.scalar(select(DeviceType).where(DeviceType.code == body.code)) is not None:
        raise HTTPException(status_code=409, detail="Device type code already exists")
    dt = DeviceType(**body.model_dump())
    db.add(dt)
    await db.flush()
    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="asset.device_type_created",
        resource_type="device_type",
        resource_id=str(dt.id),
    )
    await db.commit()
    await db.refresh(dt)
    return _device_type_out(dt)


@router.patch("/device-types/{type_id}", response_model=DeviceTypeOut)
async def update_device_type(
    type_id: UUID,
    body: DeviceTypeUpdate,
    _: Principal = Depends(require_permission("platform:device:write")),
    db: AsyncSession = Depends(get_db),
) -> DeviceTypeOut:
    dt = await db.get(DeviceType, type_id)
    if dt is None:
        raise HTTPException(status_code=404, detail="Device type not found")
    for field in ("name", "category", "description", "allowed_commands"):
        val = getattr(body, field)
        if val is not None:
            setattr(dt, field, val)
    await db.commit()
    await db.refresh(dt)
    return _device_type_out(dt)


@router.delete("/device-types/{type_id}", status_code=204)
async def delete_device_type(
    type_id: UUID,
    _: Principal = Depends(require_permission("platform:device:write")),
    db: AsyncSession = Depends(get_db),
) -> None:
    dt = await db.get(DeviceType, type_id)
    if dt is None:
        raise HTTPException(status_code=404, detail="Device type not found")
    await db.delete(dt)
    await db.commit()


# ---------- Devices ----------
@router.get("/devices", response_model=CursorPage[DeviceOut])
async def list_devices(
    site_id: UUID | None = None,
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    principal: Principal = Depends(require_permission("platform:device:read")),
    db: AsyncSession = Depends(get_db),
) -> CursorPage[DeviceOut]:
    stmt = select(Device).order_by(Device.created_at.desc(), Device.id.desc())
    if site_id is not None:
        require_site_access(principal, site_id)
        stmt = stmt.where(Device.site_id == site_id)
    elif not principal.is_superuser and principal.site_ids is not None:
        stmt = stmt.where(Device.site_id.in_(list(principal.site_ids)))

    if cursor:
        ts, cid = decode_cursor(cursor)
        stmt = stmt.where(
            or_(Device.created_at < ts, and_(Device.created_at == ts, Device.id < cid))
        )
    rows = list(await db.scalars(stmt.limit(limit + 1)))
    has_more = len(rows) > limit
    items = rows[:limit]
    next_cursor = encode_cursor(items[-1].created_at, items[-1].id) if has_more and items else None
    return CursorPage(
        items=[_device_out(d) for d in items],
        next_cursor=next_cursor,
        has_more=has_more,
    )


@router.get("/devices/{device_id}", response_model=DeviceOut)
async def get_device(
    device_id: UUID,
    principal: Principal = Depends(require_permission("platform:device:read")),
    db: AsyncSession = Depends(get_db),
) -> DeviceOut:
    device = await db.get(Device, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    require_site_access(principal, device.site_id)
    return _device_out(device)


@router.post("/devices", response_model=DeviceOut, status_code=201)
async def create_device(
    body: DeviceCreate,
    request: Request,
    principal: Principal = Depends(require_permission("platform:device:write")),
    db: AsyncSession = Depends(get_db),
) -> DeviceOut:
    require_site_access(principal, body.site_id)
    site = await db.get(Site, body.site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found")
    if await db.get(DeviceType, body.device_type_id) is None:
        raise HTTPException(status_code=404, detail="Device type not found")

    existing = await db.scalar(
        select(Device).where(
            Device.site_id == body.site_id,
            Device.device_key == body.device_key,
        )
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="Device key already exists in this site")

    mqtt_topic = body.mqtt_topic or f"{site.site_key}/{body.device_key}"
    device = Device(
        site_id=body.site_id,
        device_type_id=body.device_type_id,
        device_key=body.device_key,
        name=body.name,
        mqtt_topic=mqtt_topic,
        serial_number=body.serial_number,
        firmware=body.firmware,
        is_enabled=body.is_enabled,
        metadata_json=body.metadata,
        status_row=DeviceStatus(status="OFFLINE"),
    )
    db.add(device)
    await db.flush()
    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="asset.device_created",
        resource_type="device",
        resource_id=str(device.id),
        site_id=device.site_id,
        request=request,
        details={"device_key": device.device_key, "mqtt_topic": device.mqtt_topic},
    )
    await db.commit()
    await db.refresh(device)
    return _device_out(device)


@router.patch("/devices/{device_id}", response_model=DeviceOut)
async def update_device(
    device_id: UUID,
    body: DeviceUpdate,
    request: Request,
    principal: Principal = Depends(require_permission("platform:device:write")),
    db: AsyncSession = Depends(get_db),
) -> DeviceOut:
    device = await db.get(Device, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    require_site_access(principal, device.site_id)

    for field in (
        "device_type_id",
        "name",
        "mqtt_topic",
        "serial_number",
        "firmware",
        "is_enabled",
    ):
        val = getattr(body, field)
        if val is not None:
            setattr(device, field, val)
    if body.metadata is not None:
        device.metadata_json = body.metadata

    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="asset.device_updated",
        resource_type="device",
        resource_id=str(device.id),
        site_id=device.site_id,
        request=request,
    )
    await db.commit()
    await db.refresh(device)
    return _device_out(device)


@router.delete("/devices/{device_id}", status_code=204)
async def delete_device(
    device_id: UUID,
    request: Request,
    principal: Principal = Depends(require_permission("platform:device:write")),
    db: AsyncSession = Depends(get_db),
) -> None:
    device = await db.get(Device, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    require_site_access(principal, device.site_id)
    await db.delete(device)
    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="asset.device_deleted",
        resource_type="device",
        resource_id=str(device_id),
        site_id=device.site_id,
        request=request,
    )
    await db.commit()


# ---------- Metric Definitions ----------
@router.get("/metrics", response_model=list[MetricDefinitionOut])
async def list_metrics(
    device_type_id: UUID | None = None,
    _: Principal = Depends(require_permission("platform:device:read")),
    db: AsyncSession = Depends(get_db),
) -> list[MetricDefinitionOut]:
    stmt = select(MetricDefinition).order_by(MetricDefinition.key)
    if device_type_id is not None:
        stmt = stmt.where(MetricDefinition.device_type_id == device_type_id)
    rows = list(await db.scalars(stmt))
    return [_metric_out(m) for m in rows]


@router.post("/metrics", response_model=MetricDefinitionOut, status_code=201)
async def create_metric(
    body: MetricDefinitionCreate,
    _: Principal = Depends(require_permission("platform:device:write")),
    db: AsyncSession = Depends(get_db),
) -> MetricDefinitionOut:
    existing = await db.scalar(
        select(MetricDefinition).where(
            MetricDefinition.device_type_id == body.device_type_id,
            MetricDefinition.key == body.key,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail="Metric key already exists for this device type",
        )
    metric = MetricDefinition(**body.model_dump())
    db.add(metric)
    await db.commit()
    await db.refresh(metric)
    return _metric_out(metric)


@router.patch("/metrics/{metric_id}", response_model=MetricDefinitionOut)
async def update_metric(
    metric_id: UUID,
    body: MetricDefinitionUpdate,
    _: Principal = Depends(require_permission("platform:device:write")),
    db: AsyncSession = Depends(get_db),
) -> MetricDefinitionOut:
    metric = await db.get(MetricDefinition, metric_id)
    if metric is None:
        raise HTTPException(status_code=404, detail="Metric definition not found")
    for field in (
        "label",
        "unit",
        "min_value",
        "max_value",
        "warn_threshold",
        "crit_threshold",
        "digits",
    ):
        val = getattr(body, field)
        if val is not None:
            setattr(metric, field, val)
    await db.commit()
    await db.refresh(metric)
    return _metric_out(metric)


@router.delete("/metrics/{metric_id}", status_code=204)
async def delete_metric(
    metric_id: UUID,
    _: Principal = Depends(require_permission("platform:device:write")),
    db: AsyncSession = Depends(get_db),
) -> None:
    metric = await db.get(MetricDefinition, metric_id)
    if metric is None:
        raise HTTPException(status_code=404, detail="Metric definition not found")
    await db.delete(metric)
    await db.commit()
