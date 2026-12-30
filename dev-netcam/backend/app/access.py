"""Who is calling, and which cameras they may touch. Everything is default-deny."""
import hashlib
import hmac
from dataclasses import dataclass

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy import text

from . import queries
from .config import settings
from .db import get_db
from .models import User
from .security import read_session

ADMIN_ID = 0  # the .env admin; it has no database row


@dataclass(frozen=True)
class Principal:
    id: int
    username: str
    is_admin: bool


def admin_version() -> str:
    """Changes when ADMIN_PASSWORD changes, which ends old admin sessions."""
    return hmac.new(settings.session_secret.encode(), settings.admin_password.encode(),
                    hashlib.sha256).hexdigest()[:16]


async def current_user(session: str = Cookie(default=""), db=Depends(get_db)) -> Principal:
    claims = read_session(session, settings.session_secret)
    if claims:
        user_id, version = claims
        if user_id == ADMIN_ID:
            if version == admin_version():
                return Principal(ADMIN_ID, settings.admin_user, True)
        else:
            # Read on every request, so disabling a user takes effect at once.
            user = await db.get(User, user_id)
            if user and user.enabled and version == str(user.token_version):
                return Principal(user.id, user.username, False)
    raise HTTPException(401, "login required")


async def require_admin(who: Principal = Depends(current_user)) -> Principal:
    if not who.is_admin:
        raise HTTPException(403, "administrator only")
    return who


async def allowed(db, who: Principal, permission: str) -> set[int] | None:
    """Camera ids for a permission. None means unrestricted (super-admin)."""
    if who.is_admin:
        return None
    rows = await db.execute(text(queries.ALLOWED_CAMERAS), {"user_id": who.id, "permission": permission})
    return set(rows.scalars())


async def ensure(db, who: Principal, permission: str, camera_id: int) -> None:
    ids = await allowed(db, who, permission)
    if ids is not None and camera_id not in ids:
        # 404, not 403, so users cannot discover cameras they were not given.
        raise HTTPException(404, "not found")
