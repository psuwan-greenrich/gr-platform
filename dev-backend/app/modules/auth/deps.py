from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.security import decode_access_token, hash_token
from app.modules.auth.models import ApiKey


@dataclass(slots=True)
class Principal:
    """Authenticated caller identity, permissions, and site scope."""

    actor_type: str  # "user" | "api_key"
    actor_id: str
    username: str
    roles: set[str]
    permissions: set[str]
    site_ids: set[UUID] | None  # None means unrestricted (superuser or unscoped key)
    is_superuser: bool = False

    def has_permission(self, code: str) -> bool:
        return self.is_superuser or code in self.permissions or "*" in self.permissions

    def has_site_access(self, site_id: UUID) -> bool:
        return self.is_superuser or self.site_ids is None or site_id in self.site_ids


async def get_current_principal(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Principal:
    """Authenticate caller via Bearer JWT, X-API-Key, or gr_access cookie."""
    auth_header = request.headers.get("authorization", "")
    api_key_header = request.headers.get("x-api-key", "")
    cookie_token = request.cookies.get("gr_access", "")

    token = ""
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
    elif cookie_token:
        token = cookie_token.strip()

    if token:
        try:
            claims = decode_access_token(token)
        except jwt.PyJWTError as exc:
            raise HTTPException(status_code=401, detail="Invalid or expired access token") from exc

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

    if api_key_header:
        key_hash = hash_token(api_key_header.strip())
        api_key = await db.scalar(select(ApiKey).where(ApiKey.key_hash == key_hash))
        now = datetime.now(UTC)
        if (
            api_key is None
            or api_key.revoked_at is not None
            or (api_key.expires_at is not None and api_key.expires_at <= now)
        ):
            raise HTTPException(status_code=401, detail="Invalid or expired API key")

        site_ids = (
            {UUID(s) for s in api_key.site_ids} if api_key.site_ids is not None else None
        )
        return Principal(
            actor_type="api_key",
            actor_id=str(api_key.id),
            username=f"apikey:{api_key.name}",
            roles=set(),
            permissions=set(api_key.scopes or []),
            site_ids=site_ids,
            is_superuser=False,
        )

    raise HTTPException(status_code=401, detail="Authentication required")


def require_permission(
    permission_code: str,
) -> Callable[[Principal], Coroutine[Any, Any, Principal]]:
    """Dependency requiring a specific `<service>:<resource>:<action>` permission."""

    async def _checker(principal: Principal = Depends(get_current_principal)) -> Principal:
        if not principal.has_permission(permission_code):
            raise HTTPException(
                status_code=403,
                detail=f"Missing required permission: {permission_code}",
            )
        return principal

    return _checker


def require_site_access(principal: Principal, site_id: UUID) -> None:
    """Enforce site scoping: returns 404 when a site is outside the caller's scope."""
    if not principal.has_site_access(site_id):
        raise HTTPException(status_code=404, detail="Site not found")
