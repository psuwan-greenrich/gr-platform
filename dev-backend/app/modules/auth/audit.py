from typing import Any
from uuid import UUID

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import AuditLog


async def record_audit_log(
    db: AsyncSession,
    *,
    actor_type: str,
    actor_id: str,
    action: str,
    resource_type: str,
    resource_id: str = "",
    site_id: UUID | None = None,
    request: Request | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    """Append an immutable audit log entry."""
    ip_address = ""
    user_agent = ""
    if request is not None:
        ip_address = request.client.host if request.client else ""
        user_agent = request.headers.get("user-agent", "")[:500]

    entry = AuditLog(
        actor_type=actor_type,
        actor_id=actor_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        site_id=site_id,
        ip_address=ip_address,
        user_agent=user_agent,
        details=details or {},
    )
    db.add(entry)
    await db.flush()
    return entry
