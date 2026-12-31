from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_db
from app.core.ratelimit import enforce_auth_rate_limit
from app.core.security import (
    constant_time_equals,
    create_access_token,
    generate_opaque_token,
    get_jwks,
    hash_password,
    hash_token,
    verify_password,
)
from app.modules.assets.models import Site
from app.modules.auth.audit import record_audit_log
from app.modules.auth.deps import Principal, get_current_principal
from app.modules.auth.models import RefreshToken, Role, User, UserSite
from app.modules.auth.schemas import (
    LoginRequest,
    LogoutRequest,
    MeResponse,
    RefreshRequest,
    TokenResponse,
)

well_known_router = APIRouter(tags=["auth"])
router = APIRouter(prefix="/auth", tags=["auth"])

# Dummy Argon2id hash to equalize timing on unknown usernames.
_DUMMY_HASH = hash_password("greenrich-dummy-password-for-timing")


def _build_user_claims(user: User) -> tuple[list[str], list[str], list[str] | None]:
    roles = sorted({r.name for r in user.roles})
    permissions = sorted({p.code for r in user.roles for p in r.permissions})
    site_ids = None if user.is_superuser else [str(s.site_id) for s in user.sites]
    return roles, permissions, site_ids


def _set_auth_cookies(
    response: Response,
    *,
    access_token: str,
    refresh_token: str,
    access_ttl: int,
    refresh_ttl_days: int,
    secure: bool,
) -> None:
    csrf_token = generate_opaque_token(16)
    response.set_cookie(
        "gr_access",
        access_token,
        httponly=True,
        samesite="lax",
        secure=secure,
        max_age=access_ttl,
        path="/",
    )
    response.set_cookie(
        "gr_refresh",
        refresh_token,
        httponly=True,
        samesite="lax",
        secure=secure,
        max_age=refresh_ttl_days * 86400,
        path="/api/v1/auth",
    )
    response.set_cookie(
        "gr_csrf",
        csrf_token,
        httponly=False,
        samesite="lax",
        secure=secure,
        max_age=refresh_ttl_days * 86400,
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie("gr_access", path="/")
    response.delete_cookie("gr_refresh", path="/api/v1/auth")
    response.delete_cookie("gr_csrf", path="/")


@well_known_router.get("/.well-known/jwks.json")
async def jwks() -> dict[str, list[dict[str, str]]]:
    """Expose public signing keys in JWK Set format."""
    return get_jwks()


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Authenticate with username or email and issue EdDSA access + rotated refresh tokens."""
    settings = get_settings()
    ident = body.username.strip().lower()
    user = await db.scalar(
        select(User).where((User.username == ident) | (User.email == ident))
    )
    valid = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)

    if (not valid or user is None) and settings.users_url:
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                vr = await client.post(
                    f"{settings.users_url.rstrip('/')}/api/v1/auth/verify",
                    json={"username": ident, "password": body.password},
                )
            if vr.status_code == 200 and vr.json().get("valid"):
                vdata = vr.json()
                is_su = bool(vdata.get("is_superuser", False))
                role_name = "admin" if is_su else "operator"
                role = await db.scalar(select(Role).where(Role.name == role_name))
                site_keys = list(vdata.get("site_keys") or [])
                matched_sites = (
                    list(await db.scalars(select(Site).where(Site.site_key.in_(site_keys))))
                    if site_keys
                    else []
                )
                uname = str(vdata["username"]).lower()
                uemail = str(vdata["email"]).lower()
                if user is None:
                    user = User(
                        username=uname,
                        email=uemail,
                        full_name=str(vdata.get("full_name", "")),
                        password_hash=hash_password(body.password),
                        is_active=True,
                        is_superuser=is_su,
                        roles=[role] if role else [],
                        sites=[UserSite(site_id=s.id) for s in matched_sites],
                    )
                    db.add(user)
                else:
                    user.is_superuser = is_su
                    user.password_hash = hash_password(body.password)
                    if role:
                        user.roles = [role]
                    if not is_su:
                        user.sites = [
                            UserSite(user_id=user.id, site_id=s.id) for s in matched_sites
                        ]
                await db.flush()
                await db.refresh(user)
                valid = True
        except httpx.HTTPError:
            pass

    if not valid or user is None or not user.is_active:
        await record_audit_log(
            db,
            actor_type="anonymous",
            actor_id=ident[:64],
            action="auth.login_failed",
            resource_type="user",
            resource_id=str(user.id) if user else ident[:64],
            request=request,
        )
        await db.commit()
        raise HTTPException(status_code=401, detail="Invalid credentials")

    roles, permissions, site_ids = _build_user_claims(user)
    access_token = create_access_token(
        subject=str(user.id),
        username=user.username,
        roles=roles,
        permissions=permissions,
        site_ids=site_ids,
        is_superuser=user.is_superuser,
    )
    raw_refresh = generate_opaque_token(32)
    refresh_row = RefreshToken(
        user_id=user.id,
        family_id=uuid4(),
        token_hash=hash_token(raw_refresh),
        expires_at=datetime.now(UTC) + timedelta(days=settings.jwt_refresh_ttl_days),
    )
    db.add(refresh_row)
    await record_audit_log(
        db,
        actor_type="user",
        actor_id=str(user.id),
        action="auth.login",
        resource_type="user",
        resource_id=str(user.id),
        request=request,
        details={"use_cookies": body.use_cookies},
    )
    await db.commit()

    if body.use_cookies:
        _set_auth_cookies(
            response,
            access_token=access_token,
            refresh_token=raw_refresh,
            access_ttl=settings.jwt_access_ttl_seconds,
            refresh_ttl_days=settings.jwt_refresh_ttl_days,
            secure=settings.cookie_secure,
        )

    return TokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in=settings.jwt_access_ttl_seconds,
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def refresh(
    request: Request,
    response: Response,
    body: RefreshRequest | None = None,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Rotate a refresh token; reuse of a previously rotated/revoked token revokes its family."""
    settings = get_settings()
    raw_token = body.refresh_token if body and body.refresh_token else None
    using_cookie = False
    if not raw_token:
        raw_token = request.cookies.get("gr_refresh")
        if raw_token:
            using_cookie = True
            csrf_cookie = request.cookies.get("gr_csrf", "")
            csrf_header = request.headers.get("x-csrf-token", "")
            if not csrf_cookie or not csrf_header or not constant_time_equals(
                csrf_cookie, csrf_header
            ):
                raise HTTPException(status_code=403, detail="CSRF token mismatch")

    if not raw_token:
        raise HTTPException(status_code=401, detail="Refresh token required")

    now = datetime.now(UTC)
    token_row = await db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_token))
    )
    if token_row is None:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    if token_row.revoked_at is not None or token_row.replaced_by_id is not None:
        # Reuse detected: revoke entire token family.
        await db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.family_id == token_row.family_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        await record_audit_log(
            db,
            actor_type="user",
            actor_id=str(token_row.user_id),
            action="auth.refresh_reuse_detected",
            resource_type="refresh_token_family",
            resource_id=str(token_row.family_id),
            request=request,
        )
        await db.commit()
        raise HTTPException(status_code=401, detail="Refresh token reuse detected")

    if token_row.expires_at <= now:
        raise HTTPException(status_code=401, detail="Refresh token expired")

    user = await db.get(User, token_row.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="User is inactive")

    new_raw_refresh = generate_opaque_token(32)
    new_row = RefreshToken(
        user_id=user.id,
        family_id=token_row.family_id,
        token_hash=hash_token(new_raw_refresh),
        expires_at=now + timedelta(days=settings.jwt_refresh_ttl_days),
    )
    db.add(new_row)
    await db.flush()

    token_row.revoked_at = now
    token_row.replaced_by_id = new_row.id

    roles, permissions, site_ids = _build_user_claims(user)
    access_token = create_access_token(
        subject=str(user.id),
        username=user.username,
        roles=roles,
        permissions=permissions,
        site_ids=site_ids,
        is_superuser=user.is_superuser,
    )
    await db.commit()

    if using_cookie:
        _set_auth_cookies(
            response,
            access_token=access_token,
            refresh_token=new_raw_refresh,
            access_ttl=settings.jwt_access_ttl_seconds,
            refresh_ttl_days=settings.jwt_refresh_ttl_days,
            secure=settings.cookie_secure,
        )

    return TokenResponse(
        access_token=access_token,
        refresh_token=new_raw_refresh,
        expires_in=settings.jwt_access_ttl_seconds,
    )


@router.post("/logout", status_code=204)
async def logout(
    request: Request,
    response: Response,
    body: LogoutRequest | None = None,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Revoke the supplied refresh token family and clear auth cookies."""
    raw_token = (
        body.refresh_token if body and body.refresh_token else None
    ) or request.cookies.get("gr_refresh")
    now = datetime.now(UTC)
    if raw_token:
        token_row = await db.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_token))
        )
        if token_row is not None:
            await db.execute(
                update(RefreshToken)
                .where(
                    RefreshToken.family_id == token_row.family_id,
                    RefreshToken.revoked_at.is_(None),
                )
                .values(revoked_at=now)
            )
            await record_audit_log(
                db,
                actor_type="user",
                actor_id=str(token_row.user_id),
                action="auth.logout",
                resource_type="refresh_token_family",
                resource_id=str(token_row.family_id),
                request=request,
            )
            await db.commit()
    _clear_auth_cookies(response)


@router.get("/me", response_model=MeResponse)
async def me(principal: Principal = Depends(get_current_principal)) -> MeResponse:
    """Return current authenticated principal identity, roles, permissions, and site scope."""
    return MeResponse(
        id=principal.actor_id,
        actor_type=principal.actor_type,
        username=principal.username,
        roles=sorted(principal.roles),
        permissions=sorted(principal.permissions),
        site_ids=sorted(str(s) for s in principal.site_ids)
        if principal.site_ids is not None
        else None,
        is_superuser=principal.is_superuser,
    )
