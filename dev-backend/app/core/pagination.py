import base64
import json
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class CursorPage[T](BaseModel):
    """Cursor-paginated response envelope."""

    items: list[T]
    next_cursor: str | None = None
    has_more: bool = False


def encode_cursor(created_at: datetime, item_id: UUID) -> str:
    """Encode (created_at, id) into an opaque base64url cursor."""
    payload = {"ts": created_at.isoformat(), "id": str(item_id)}
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def decode_cursor(cursor: str) -> tuple[datetime, UUID]:
    """Decode an opaque cursor back into (created_at, id)."""
    padded = cursor + "=" * (-len(cursor) % 4)
    data = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
    return datetime.fromisoformat(data["ts"]), UUID(data["id"])
