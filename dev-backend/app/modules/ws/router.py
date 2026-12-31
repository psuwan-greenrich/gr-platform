import asyncio
import json
from uuid import UUID

import asyncpg
import jwt
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.core.config import get_settings
from app.core.events_bus import LIVE_EVENTS_CHANNEL
from app.core.security import decode_access_token
from app.modules.auth.deps import Principal

router = APIRouter(tags=["live"])


def _authenticate_ws(websocket: WebSocket, token: str | None) -> Principal | None:
    raw = token
    if not raw:
        auth_header = websocket.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            raw = auth_header[7:].strip()
    if not raw:
        return None
    try:
        claims = decode_access_token(raw)
    except jwt.PyJWTError:
        return None

    raw_sites = claims.get("site_ids")
    site_ids = {UUID(s) for s in raw_sites} if raw_sites is not None else None
    return Principal(
        actor_type="user",
        actor_id=str(claims["sub"]),
        username=str(claims.get("username", "")),
        roles=set(claims.get("roles", [])),
        permissions=set(claims.get("permissions", [])),
        site_ids=site_ids,
        is_superuser=bool(claims.get("is_superuser", False)),
    )


@router.websocket("/ws")
async def live_events_ws(
    websocket: WebSocket,
    token: str | None = Query(default=None),
) -> None:
    """Stream live alarms, device status, and command results over WebSocket."""
    principal = _authenticate_ws(websocket, token)
    if principal is None:
        await websocket.close(code=4401)
        return

    await websocket.accept()
    queue: asyncio.Queue[str] = asyncio.Queue(maxsize=200)

    settings = get_settings()
    dsn = settings.database_url.replace("postgresql+asyncpg://", "postgresql://")
    conn: asyncpg.Connection | None = None

    def _on_notify(_conn: object, _pid: int, _channel: str, payload: str) -> None:
        try:
            data = json.loads(payload)
            raw_site = data.get("site_id")
            if raw_site:
                sid = UUID(raw_site)
                if not principal.has_site_access(sid):
                    return
            queue.put_nowait(payload)
        except Exception:
            pass

    try:
        conn = await asyncpg.connect(dsn)
        await conn.add_listener(LIVE_EVENTS_CHANNEL, _on_notify)

        async def _sender() -> None:
            while True:
                msg = await queue.get()
                await websocket.send_text(msg)

        async def _receiver() -> None:
            while True:
                await websocket.receive_text()

        sender_task = asyncio.create_task(_sender())
        receiver_task = asyncio.create_task(_receiver())
        done, pending = await asyncio.wait(
            [sender_task, receiver_task],
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()
        for task in done:
            _ = task.exception()
    except WebSocketDisconnect:
        pass
    finally:
        if conn is not None:
            await conn.close()
