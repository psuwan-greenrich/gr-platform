from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import jsonschema
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_db
from app.core.mqtt import publish_mqtt_message
from app.modules.assets.models import Device, DeviceStatus, Site
from app.modules.auth.audit import record_audit_log
from app.modules.auth.deps import Principal, require_permission, require_site_access
from app.modules.control.models import Command
from app.modules.telemetry.router import safe_telemetry_table

router = APIRouter(prefix="/control", tags=["control"])


class CommandRequest(BaseModel):
    command: str = Field(min_length=1, max_length=64)
    payload: dict[str, Any] = Field(default_factory=dict)
    confirm: bool = False
    ttl_seconds: int = Field(default=60, ge=5, le=3600)


class CommandOut(BaseModel):
    id: UUID
    site_id: UUID
    device_id: UUID
    command_name: str
    payload: dict[str, Any]
    state: str
    is_critical: bool
    idempotency_key: str | None
    requested_by: str
    expires_at: datetime
    ack_payload: dict[str, Any] | None
    error_message: str
    sent_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


def _cmd_out(c: Command) -> CommandOut:
    return CommandOut(
        id=c.id,
        site_id=c.site_id,
        device_id=c.device_id,
        command_name=c.command_name,
        payload=c.payload,
        state=c.state,
        is_critical=c.is_critical,
        idempotency_key=c.idempotency_key,
        requested_by=c.requested_by,
        expires_at=c.expires_at,
        ack_payload=c.ack_payload,
        error_message=c.error_message,
        sent_at=c.sent_at,
        completed_at=c.completed_at,
        created_at=c.created_at,
        updated_at=c.updated_at,
    )


async def _is_device_online(db: AsyncSession, device: Device) -> bool:
    """Check device_status or latest mqtt_consumer timestamp to ensure device is online."""
    settings = get_settings()
    now = datetime.now(UTC)
    status_row = await db.get(DeviceStatus, device.id)
    if (
        status_row is not None
        and status_row.status in {"ONLINE", "WARNING", "CRITICAL"}
        and status_row.last_seen_at is not None
        and (now - status_row.last_seen_at).total_seconds() <= settings.offline_threshold_seconds
    ):
        return True

    table = safe_telemetry_table()
    try:
        latest_ts = await db.scalar(
            text(f"SELECT MAX(time) FROM {table} WHERE topic = :topic"),
            {"topic": device.mqtt_topic},
        )
        if (
            isinstance(latest_ts, datetime)
            and (now - latest_ts).total_seconds() <= settings.offline_threshold_seconds
        ):
            return True
    except Exception:
        return False
    return False


@router.post("/devices/{device_id}/command", response_model=CommandOut, status_code=202)
async def send_device_command(
    device_id: UUID,
    body: CommandRequest,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    principal: Principal = Depends(require_permission("platform:control:send")),
    db: AsyncSession = Depends(get_db),
) -> CommandOut:
    """Validate, allow-list, and dispatch a command via MQTT QoS 1 (non-retained)."""
    device = await db.get(Device, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    require_site_access(principal, device.site_id)

    if not device.is_enabled:
        raise HTTPException(status_code=409, detail="Device is disabled")

    # Idempotency check
    if idempotency_key:
        existing = await db.scalar(
            select(Command).where(
                Command.device_id == device_id,
                Command.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            return _cmd_out(existing)

    # Allow-list lookup on device_type.allowed_commands
    spec = next(
        (
            c
            for c in (device.device_type.allowed_commands or [])
            if c.get("name") == body.command
        ),
        None,
    )
    if spec is None:
        raise HTTPException(status_code=400, detail=f"Command '{body.command}' is not allow-listed")
    if not spec.get("enabled", False):
        raise HTTPException(status_code=403, detail=f"Command '{body.command}' is disabled")

    is_critical = bool(spec.get("critical", False))
    if is_critical:
        if not principal.has_permission("platform:control:critical"):
            raise HTTPException(
                status_code=403,
                detail="Missing required permission: platform:control:critical",
            )
        if not body.confirm:
            raise HTTPException(
                status_code=422,
                detail="Critical commands require confirm=true",
            )

    # Validate payload against JSON Schema
    schema = spec.get("schema")
    if isinstance(schema, dict):
        try:
            jsonschema.validate(instance=body.payload, schema=schema)
        except jsonschema.ValidationError as exc:
            raise HTTPException(
                status_code=422, detail=f"Invalid command payload: {exc.message}"
            ) from exc

    # Never queue for offline devices
    if not await _is_device_online(db, device):
        raise HTTPException(
            status_code=409,
            detail="Device is offline; commands cannot be queued for offline devices",
        )

    site = await db.get(Site, device.site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found")

    now = datetime.now(UTC)
    cmd_id = uuid4()
    expires_at = now + timedelta(seconds=body.ttl_seconds)
    cmd = Command(
        id=cmd_id,
        site_id=site.id,
        device_id=device.id,
        command_name=body.command,
        payload=body.payload,
        state="pending",
        is_critical=is_critical,
        idempotency_key=idempotency_key,
        requested_by=principal.actor_id,
        expires_at=expires_at,
    )
    db.add(cmd)
    await db.flush()

    topic = f"iiot/{site.site_key}/{device.device_key}/cmd"
    envelope = {
        "id": str(cmd_id),
        "command": body.command,
        "payload": body.payload,
        "issued_at": now.isoformat(),
        "expires_at": expires_at.isoformat(),
    }
    try:
        await publish_mqtt_message(topic, envelope, qos=1, retain=False)
        cmd.state = "sent"
        cmd.sent_at = datetime.now(UTC)
    except Exception as exc:
        cmd.state = "failed"
        cmd.error_message = str(exc)[:500]
        cmd.completed_at = datetime.now(UTC)

    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="control.command_dispatched",
        resource_type="command",
        resource_id=str(cmd.id),
        site_id=site.id,
        request=request,
        details={
            "device_id": str(device.id),
            "command": body.command,
            "is_critical": is_critical,
            "state": cmd.state,
            "topic": topic,
        },
    )
    await db.commit()
    await db.refresh(cmd)
    return _cmd_out(cmd)


@router.get("/commands/{command_id}", response_model=CommandOut)
async def get_command(
    command_id: UUID,
    principal: Principal = Depends(require_permission("platform:control:send")),
    db: AsyncSession = Depends(get_db),
) -> CommandOut:
    """Retrieve command status and acknowledgement result."""
    cmd = await db.get(Command, command_id)
    if cmd is None:
        raise HTTPException(status_code=404, detail="Command not found")
    require_site_access(principal, cmd.site_id)
    return _cmd_out(cmd)
