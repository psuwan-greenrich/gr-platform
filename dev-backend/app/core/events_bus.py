import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

LIVE_EVENTS_CHANNEL = "gr_live_events"


async def emit_live_event(
    db: AsyncSession,
    *,
    event_type: str,
    site_id: UUID | None,
    data: dict[str, Any],
) -> None:
    """Broadcast a live event over PostgreSQL LISTEN/NOTIFY for WebSocket clients."""
    payload = json.dumps(
        {
            "type": event_type,
            "site_id": str(site_id) if site_id else None,
            "time": datetime.now(UTC).isoformat(),
            "data": data,
        },
        default=str,
    )
    await db.execute(
        text("SELECT pg_notify(:channel, :payload)"),
        {"channel": LIVE_EVENTS_CHANNEL, "payload": payload},
    )
