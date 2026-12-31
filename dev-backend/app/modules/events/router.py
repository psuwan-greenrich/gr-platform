from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.events_bus import emit_live_event
from app.core.pagination import CursorPage, decode_cursor, encode_cursor
from app.modules.auth.deps import Principal, require_permission, require_site_access
from app.modules.events.models import Event, EventOutbox, Webhook

router = APIRouter(tags=["events"])


class EventIn(BaseModel):
    id: str = Field(min_length=1, max_length=128)
    type: str = Field(min_length=1, max_length=100)
    version: str = Field(default="1.0", max_length=16)
    source: str = Field(min_length=1, max_length=64)
    site_id: UUID | None = None
    time: datetime = Field(default_factory=lambda: datetime.now(UTC))
    data: dict[str, Any] = Field(default_factory=dict)


class EventOut(BaseModel):
    id: str
    type: str
    version: str
    source: str
    site_id: UUID | None
    time: datetime
    data: dict[str, Any]
    created_at: datetime


class EventIngestResponse(BaseModel):
    id: str
    accepted: bool
    deduped: bool


class WebhookCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    url: HttpUrl
    secret: str = Field(min_length=8, max_length=255)
    event_types: list[str] = Field(default_factory=list)
    site_id: UUID | None = None
    is_enabled: bool = True


class WebhookUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    url: HttpUrl | None = None
    secret: str | None = Field(default=None, min_length=8, max_length=255)
    event_types: list[str] | None = None
    is_enabled: bool | None = None


class WebhookOut(BaseModel):
    id: UUID
    name: str
    url: str
    event_types: list[str]
    site_id: UUID | None
    is_enabled: bool
    created_at: datetime
    updated_at: datetime


def _event_out(e: Event) -> EventOut:
    return EventOut(
        id=e.id,
        type=e.type,
        version=e.version,
        source=e.source,
        site_id=e.site_id,
        time=e.time,
        data=e.data,
        created_at=e.created_at,
    )


def _webhook_out(w: Webhook) -> WebhookOut:
    return WebhookOut(
        id=w.id,
        name=w.name,
        url=w.url,
        event_types=w.event_types,
        site_id=w.site_id,
        is_enabled=w.is_enabled,
        created_at=w.created_at,
        updated_at=w.updated_at,
    )


@router.get("/events", response_model=CursorPage[EventOut])
async def list_events(
    site_id: UUID | None = None,
    event_type: str | None = Query(default=None, alias="type"),
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    principal: Principal = Depends(require_permission("platform:event:read")),
    db: AsyncSession = Depends(get_db),
) -> CursorPage[EventOut]:
    stmt = select(Event).order_by(Event.created_at.desc(), Event.id.desc())
    if site_id is not None:
        require_site_access(principal, site_id)
        stmt = stmt.where(Event.site_id == site_id)
    elif not principal.is_superuser and principal.site_ids is not None:
        stmt = stmt.where(
            or_(Event.site_id.is_(None), Event.site_id.in_(list(principal.site_ids)))
        )
    if event_type:
        stmt = stmt.where(Event.type == event_type)
    if cursor:
        ts, cid = decode_cursor(cursor)
        stmt = stmt.where(
            or_(Event.created_at < ts, and_(Event.created_at == ts, Event.id < str(cid)))
        )
    rows = list(await db.scalars(stmt.limit(limit + 1)))
    has_more = len(rows) > limit
    items = rows[:limit]
    # Note: Event.id is a string, so we use time-based pagination if UUID conversion fails;
    # for standard UUID event IDs encode_cursor works cleanly.
    next_cursor = None
    if has_more and items:
        try:
            next_cursor = encode_cursor(items[-1].created_at, UUID(items[-1].id))
        except ValueError:
            next_cursor = None
    return CursorPage(
        items=[_event_out(e) for e in items],
        next_cursor=next_cursor,
        has_more=has_more,
    )


@router.post("/events", response_model=EventIngestResponse, status_code=202)
async def ingest_event(
    body: EventIn,
    principal: Principal = Depends(require_permission("platform:event:write")),
    db: AsyncSession = Depends(get_db),
) -> EventIngestResponse:
    """Ingest a platform event; duplicates are ignored by `id`."""
    if body.site_id is not None:
        require_site_access(principal, body.site_id)

    existing = await db.get(Event, body.id)
    if existing is not None:
        return EventIngestResponse(id=body.id, accepted=True, deduped=True)

    event = Event(
        id=body.id,
        type=body.type,
        version=body.version,
        source=body.source,
        site_id=body.site_id,
        time=body.time,
        data=body.data,
    )
    db.add(event)
    await db.flush()

    # Enqueue outbox deliveries for matching enabled webhooks
    webhooks = list(await db.scalars(select(Webhook).where(Webhook.is_enabled.is_(True))))
    for wh in webhooks:
        if wh.site_id is not None and wh.site_id != body.site_id:
            continue
        if wh.event_types and body.type not in wh.event_types:
            continue
        db.add(EventOutbox(event_id=event.id, webhook_id=wh.id, status="pending"))

    await emit_live_event(
        db,
        event_type=event.type,
        site_id=event.site_id,
        data={"event_id": event.id, "source": event.source, "data": event.data},
    )
    await db.commit()
    return EventIngestResponse(id=event.id, accepted=True, deduped=False)


# ---------- Webhooks ----------
@router.get("/webhooks", response_model=list[WebhookOut])
async def list_webhooks(
    principal: Principal = Depends(require_permission("platform:event:read")),
    db: AsyncSession = Depends(get_db),
) -> list[WebhookOut]:
    stmt = select(Webhook).order_by(Webhook.created_at.desc())
    if not principal.is_superuser and principal.site_ids is not None:
        stmt = stmt.where(
            or_(Webhook.site_id.is_(None), Webhook.site_id.in_(list(principal.site_ids)))
        )
    rows = list(await db.scalars(stmt))
    return [_webhook_out(w) for w in rows]


@router.post("/webhooks", response_model=WebhookOut, status_code=201)
async def create_webhook(
    body: WebhookCreate,
    principal: Principal = Depends(require_permission("platform:event:write")),
    db: AsyncSession = Depends(get_db),
) -> WebhookOut:
    if body.site_id is not None:
        require_site_access(principal, body.site_id)
    wh = Webhook(
        name=body.name,
        url=str(body.url),
        secret=body.secret,
        event_types=body.event_types,
        site_id=body.site_id,
        is_enabled=body.is_enabled,
    )
    db.add(wh)
    await db.commit()
    await db.refresh(wh)
    return _webhook_out(wh)


@router.patch("/webhooks/{webhook_id}", response_model=WebhookOut)
async def update_webhook(
    webhook_id: UUID,
    body: WebhookUpdate,
    principal: Principal = Depends(require_permission("platform:event:write")),
    db: AsyncSession = Depends(get_db),
) -> WebhookOut:
    wh = await db.get(Webhook, webhook_id)
    if wh is None:
        raise HTTPException(status_code=404, detail="Webhook not found")
    if wh.site_id is not None:
        require_site_access(principal, wh.site_id)
    if body.name is not None:
        wh.name = body.name
    if body.url is not None:
        wh.url = str(body.url)
    if body.secret is not None:
        wh.secret = body.secret
    if body.event_types is not None:
        wh.event_types = body.event_types
    if body.is_enabled is not None:
        wh.is_enabled = body.is_enabled
    await db.commit()
    await db.refresh(wh)
    return _webhook_out(wh)


@router.delete("/webhooks/{webhook_id}", status_code=204)
async def delete_webhook(
    webhook_id: UUID,
    principal: Principal = Depends(require_permission("platform:event:write")),
    db: AsyncSession = Depends(get_db),
) -> None:
    wh = await db.get(Webhook, webhook_id)
    if wh is None:
        raise HTTPException(status_code=404, detail="Webhook not found")
    if wh.site_id is not None:
        require_site_access(principal, wh.site_id)
    await db.delete(wh)
    await db.commit()
