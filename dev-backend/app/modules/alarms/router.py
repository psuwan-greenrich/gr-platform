from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.events_bus import emit_live_event
from app.core.pagination import CursorPage, decode_cursor, encode_cursor
from app.modules.alarms.models import Alarm, AlarmRule
from app.modules.auth.audit import record_audit_log
from app.modules.auth.deps import Principal, require_permission, require_site_access

router = APIRouter(tags=["alarms"])


class AlarmRuleCreate(BaseModel):
    site_id: UUID | None = None
    device_id: UUID | None = None
    name: str = Field(min_length=1, max_length=160)
    metric_key: str = Field(min_length=1, max_length=64)
    operator: Literal["gt", "gte", "lt", "lte", "eq"]
    threshold: float
    severity: Literal["info", "warning", "critical"] = "warning"
    is_enabled: bool = True
    cooldown_seconds: int = Field(default=120, ge=0, le=86400)


class AlarmRuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    operator: Literal["gt", "gte", "lt", "lte", "eq"] | None = None
    threshold: float | None = None
    severity: Literal["info", "warning", "critical"] | None = None
    is_enabled: bool | None = None
    cooldown_seconds: int | None = Field(default=None, ge=0, le=86400)


class AlarmRuleOut(BaseModel):
    id: UUID
    site_id: UUID | None
    device_id: UUID | None
    name: str
    metric_key: str
    operator: str
    threshold: float
    severity: str
    is_enabled: bool
    cooldown_seconds: int
    created_at: datetime
    updated_at: datetime


class AlarmOut(BaseModel):
    id: UUID
    rule_id: UUID | None
    site_id: UUID
    device_id: UUID
    severity: str
    status: str
    metric_key: str
    metric_value: float
    threshold: float
    message: str
    acknowledged_by: str | None
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    triggered_at: datetime
    created_at: datetime


def _rule_out(r: AlarmRule) -> AlarmRuleOut:
    return AlarmRuleOut(
        id=r.id,
        site_id=r.site_id,
        device_id=r.device_id,
        name=r.name,
        metric_key=r.metric_key,
        operator=r.operator,
        threshold=r.threshold,
        severity=r.severity,
        is_enabled=r.is_enabled,
        cooldown_seconds=r.cooldown_seconds,
        created_at=r.created_at,
        updated_at=r.updated_at,
    )


def _alarm_out(a: Alarm) -> AlarmOut:
    return AlarmOut(
        id=a.id,
        rule_id=a.rule_id,
        site_id=a.site_id,
        device_id=a.device_id,
        severity=a.severity,
        status=a.status,
        metric_key=a.metric_key,
        metric_value=a.metric_value,
        threshold=a.threshold,
        message=a.message,
        acknowledged_by=a.acknowledged_by,
        acknowledged_at=a.acknowledged_at,
        resolved_at=a.resolved_at,
        triggered_at=a.triggered_at,
        created_at=a.created_at,
    )


# ---------- Alarm Rules ----------
@router.get("/alarm-rules", response_model=list[AlarmRuleOut])
async def list_alarm_rules(
    site_id: UUID | None = None,
    principal: Principal = Depends(require_permission("platform:alarm:read")),
    db: AsyncSession = Depends(get_db),
) -> list[AlarmRuleOut]:
    stmt = select(AlarmRule).order_by(AlarmRule.created_at.desc())
    if site_id is not None:
        require_site_access(principal, site_id)
        stmt = stmt.where(AlarmRule.site_id == site_id)
    elif not principal.is_superuser and principal.site_ids is not None:
        stmt = stmt.where(
            or_(AlarmRule.site_id.is_(None), AlarmRule.site_id.in_(list(principal.site_ids)))
        )
    rows = list(await db.scalars(stmt))
    return [_rule_out(r) for r in rows]


@router.post("/alarm-rules", response_model=AlarmRuleOut, status_code=201)
async def create_alarm_rule(
    body: AlarmRuleCreate,
    principal: Principal = Depends(require_permission("platform:alarm:write")),
    db: AsyncSession = Depends(get_db),
) -> AlarmRuleOut:
    if body.site_id is not None:
        require_site_access(principal, body.site_id)
    elif not principal.is_superuser and principal.site_ids is not None:
        raise HTTPException(status_code=403, detail="Global alarm rules require superuser access")

    rule = AlarmRule(**body.model_dump())
    db.add(rule)
    await db.commit()
    await db.refresh(rule)
    return _rule_out(rule)


@router.patch("/alarm-rules/{rule_id}", response_model=AlarmRuleOut)
async def update_alarm_rule(
    rule_id: UUID,
    body: AlarmRuleUpdate,
    principal: Principal = Depends(require_permission("platform:alarm:write")),
    db: AsyncSession = Depends(get_db),
) -> AlarmRuleOut:
    rule = await db.get(AlarmRule, rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Alarm rule not found")
    if rule.site_id is not None:
        require_site_access(principal, rule.site_id)
    for field in ("name", "operator", "threshold", "severity", "is_enabled", "cooldown_seconds"):
        val = getattr(body, field)
        if val is not None:
            setattr(rule, field, val)
    await db.commit()
    await db.refresh(rule)
    return _rule_out(rule)


@router.delete("/alarm-rules/{rule_id}", status_code=204)
async def delete_alarm_rule(
    rule_id: UUID,
    principal: Principal = Depends(require_permission("platform:alarm:write")),
    db: AsyncSession = Depends(get_db),
) -> None:
    rule = await db.get(AlarmRule, rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Alarm rule not found")
    if rule.site_id is not None:
        require_site_access(principal, rule.site_id)
    await db.delete(rule)
    await db.commit()


# ---------- Alarms ----------
@router.get("/alarms", response_model=CursorPage[AlarmOut])
async def list_alarms(
    site_id: UUID | None = None,
    device_id: UUID | None = None,
    status: Literal["active", "acknowledged", "resolved"] | None = None,
    severity: Literal["info", "warning", "critical"] | None = None,
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    principal: Principal = Depends(require_permission("platform:alarm:read")),
    db: AsyncSession = Depends(get_db),
) -> CursorPage[AlarmOut]:
    stmt = select(Alarm).order_by(Alarm.created_at.desc(), Alarm.id.desc())
    if site_id is not None:
        require_site_access(principal, site_id)
        stmt = stmt.where(Alarm.site_id == site_id)
    elif not principal.is_superuser and principal.site_ids is not None:
        stmt = stmt.where(Alarm.site_id.in_(list(principal.site_ids)))

    if device_id is not None:
        stmt = stmt.where(Alarm.device_id == device_id)
    if status is not None:
        stmt = stmt.where(Alarm.status == status)
    if severity is not None:
        stmt = stmt.where(Alarm.severity == severity)
    if cursor:
        ts, cid = decode_cursor(cursor)
        stmt = stmt.where(or_(Alarm.created_at < ts, and_(Alarm.created_at == ts, Alarm.id < cid)))

    rows = list(await db.scalars(stmt.limit(limit + 1)))
    has_more = len(rows) > limit
    items = rows[:limit]
    next_cursor = encode_cursor(items[-1].created_at, items[-1].id) if has_more and items else None
    return CursorPage(
        items=[_alarm_out(a) for a in items],
        next_cursor=next_cursor,
        has_more=has_more,
    )


@router.post("/alarms/{alarm_id}/ack", response_model=AlarmOut)
async def ack_alarm(
    alarm_id: UUID,
    request: Request,
    principal: Principal = Depends(require_permission("platform:alarm:ack")),
    db: AsyncSession = Depends(get_db),
) -> AlarmOut:
    alarm = await db.get(Alarm, alarm_id)
    if alarm is None:
        raise HTTPException(status_code=404, detail="Alarm not found")
    require_site_access(principal, alarm.site_id)

    if alarm.status == "active":
        alarm.status = "acknowledged"
        alarm.acknowledged_by = principal.username or principal.actor_id
        alarm.acknowledged_at = datetime.now(UTC)

    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="alarm.acknowledged",
        resource_type="alarm",
        resource_id=str(alarm.id),
        site_id=alarm.site_id,
        request=request,
    )
    await emit_live_event(
        db,
        event_type="alarm.acknowledged",
        site_id=alarm.site_id,
        data={"alarm_id": str(alarm.id), "status": alarm.status},
    )
    await db.commit()
    await db.refresh(alarm)
    return _alarm_out(alarm)
