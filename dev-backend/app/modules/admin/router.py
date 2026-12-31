from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.pagination import CursorPage, decode_cursor, encode_cursor
from app.core.security import generate_opaque_token, hash_password, hash_token
from app.modules.auth.audit import record_audit_log
from app.modules.auth.deps import Principal, require_permission
from app.modules.auth.models import (
    ApiKey,
    AuditLog,
    Permission,
    Role,
    User,
    UserSite,
)
from app.modules.auth.schemas import (
    ApiKeyCreate,
    ApiKeyCreatedOut,
    ApiKeyOut,
    AuditLogOut,
    RoleCreate,
    RoleOut,
    RoleUpdate,
    UserCreate,
    UserOut,
    UserUpdate,
)

router = APIRouter(tags=["admin"])


def _user_to_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        is_superuser=user.is_superuser,
        roles=sorted(r.name for r in user.roles),
        site_ids=sorted(s.site_id for s in user.sites),
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


def _role_to_out(role: Role) -> RoleOut:
    return RoleOut(
        id=role.id,
        name=role.name,
        description=role.description,
        permissions=sorted(p.code for p in role.permissions),
        created_at=role.created_at,
    )


# ---------- Users ----------
@router.get("/users", response_model=CursorPage[UserOut])
async def list_users(
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    _: Principal = Depends(require_permission("platform:user:read")),
    db: AsyncSession = Depends(get_db),
) -> CursorPage[UserOut]:
    stmt = select(User).order_by(User.created_at.desc(), User.id.desc())
    if cursor:
        ts, cid = decode_cursor(cursor)
        stmt = stmt.where(
            or_(User.created_at < ts, and_(User.created_at == ts, User.id < cid))
        )
    rows = list(await db.scalars(stmt.limit(limit + 1)))
    has_more = len(rows) > limit
    items = rows[:limit]
    next_cursor = encode_cursor(items[-1].created_at, items[-1].id) if has_more and items else None
    return CursorPage(
        items=[_user_to_out(u) for u in items],
        next_cursor=next_cursor,
        has_more=has_more,
    )


@router.post("/users", response_model=UserOut, status_code=201)
async def create_user(
    body: UserCreate,
    request: Request,
    principal: Principal = Depends(require_permission("platform:user:write")),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    username = body.username.strip().lower()
    email = body.email.strip().lower()
    existing = await db.scalar(
        select(User).where((User.username == username) | (User.email == email))
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="Username or email already exists")

    roles = list(await db.scalars(select(Role).where(Role.name.in_(body.role_names))))
    if len(roles) != len(set(body.role_names)):
        raise HTTPException(status_code=400, detail="One or more role names do not exist")

    user = User(
        username=username,
        email=email,
        full_name=body.full_name,
        password_hash=hash_password(body.password),
        is_active=body.is_active,
        is_superuser=body.is_superuser,
        roles=roles,
        sites=[UserSite(site_id=sid) for sid in set(body.site_ids)],
    )
    db.add(user)
    await db.flush()
    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="admin.user_created",
        resource_type="user",
        resource_id=str(user.id),
        request=request,
        details={"username": user.username, "roles": body.role_names},
    )
    await db.commit()
    await db.refresh(user)
    return _user_to_out(user)


@router.patch("/users/{user_id}", response_model=UserOut)
async def update_user(
    user_id: UUID,
    body: UserUpdate,
    request: Request,
    principal: Principal = Depends(require_permission("platform:user:write")),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    if body.email is not None:
        user.email = body.email.strip().lower()
    if body.full_name is not None:
        user.full_name = body.full_name
    if body.password is not None:
        user.password_hash = hash_password(body.password)
    if body.is_active is not None:
        user.is_active = body.is_active
    if body.is_superuser is not None:
        user.is_superuser = body.is_superuser
    if body.role_names is not None:
        roles = list(await db.scalars(select(Role).where(Role.name.in_(body.role_names))))
        if len(roles) != len(set(body.role_names)):
            raise HTTPException(status_code=400, detail="One or more role names do not exist")
        user.roles = roles
    if body.site_ids is not None:
        user.sites = [UserSite(user_id=user.id, site_id=sid) for sid in set(body.site_ids)]

    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="admin.user_updated",
        resource_type="user",
        resource_id=str(user.id),
        request=request,
    )
    await db.commit()
    await db.refresh(user)
    return _user_to_out(user)


@router.delete("/users/{user_id}", status_code=204)
async def delete_user(
    user_id: UUID,
    request: Request,
    principal: Principal = Depends(require_permission("platform:user:write")),
    db: AsyncSession = Depends(get_db),
) -> None:
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    await db.delete(user)
    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="admin.user_deleted",
        resource_type="user",
        resource_id=str(user_id),
        request=request,
    )
    await db.commit()


# ---------- Roles ----------
@router.get("/roles", response_model=list[RoleOut])
async def list_roles(
    _: Principal = Depends(require_permission("platform:role:read")),
    db: AsyncSession = Depends(get_db),
) -> list[RoleOut]:
    roles = list(await db.scalars(select(Role).order_by(Role.name)))
    return [_role_to_out(r) for r in roles]


@router.post("/roles", response_model=RoleOut, status_code=201)
async def create_role(
    body: RoleCreate,
    request: Request,
    principal: Principal = Depends(require_permission("platform:role:write")),
    db: AsyncSession = Depends(get_db),
) -> RoleOut:
    name = body.name.strip().lower()
    if await db.scalar(select(Role).where(Role.name == name)) is not None:
        raise HTTPException(status_code=409, detail="Role already exists")

    perms = list(await db.scalars(select(Permission).where(Permission.code.in_(body.permissions))))
    if len(perms) != len(set(body.permissions)):
        raise HTTPException(status_code=400, detail="One or more permissions do not exist")

    role = Role(name=name, description=body.description, permissions=perms)
    db.add(role)
    await db.flush()
    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="admin.role_created",
        resource_type="role",
        resource_id=str(role.id),
        request=request,
        details={"name": role.name, "permissions": body.permissions},
    )
    await db.commit()
    await db.refresh(role)
    return _role_to_out(role)


@router.patch("/roles/{role_id}", response_model=RoleOut)
async def update_role(
    role_id: UUID,
    body: RoleUpdate,
    request: Request,
    principal: Principal = Depends(require_permission("platform:role:write")),
    db: AsyncSession = Depends(get_db),
) -> RoleOut:
    role = await db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=404, detail="Role not found")
    if body.description is not None:
        role.description = body.description
    if body.permissions is not None:
        perms = list(
            await db.scalars(select(Permission).where(Permission.code.in_(body.permissions)))
        )
        if len(perms) != len(set(body.permissions)):
            raise HTTPException(status_code=400, detail="One or more permissions do not exist")
        role.permissions = perms

    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="admin.role_updated",
        resource_type="role",
        resource_id=str(role.id),
        request=request,
    )
    await db.commit()
    await db.refresh(role)
    return _role_to_out(role)


@router.delete("/roles/{role_id}", status_code=204)
async def delete_role(
    role_id: UUID,
    request: Request,
    principal: Principal = Depends(require_permission("platform:role:write")),
    db: AsyncSession = Depends(get_db),
) -> None:
    role = await db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=404, detail="Role not found")
    await db.delete(role)
    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="admin.role_deleted",
        resource_type="role",
        resource_id=str(role_id),
        request=request,
    )
    await db.commit()


# ---------- API Keys ----------
@router.get("/api-keys", response_model=CursorPage[ApiKeyOut])
async def list_api_keys(
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    _: Principal = Depends(require_permission("platform:apikey:read")),
    db: AsyncSession = Depends(get_db),
) -> CursorPage[ApiKeyOut]:
    stmt = select(ApiKey).order_by(ApiKey.created_at.desc(), ApiKey.id.desc())
    if cursor:
        ts, cid = decode_cursor(cursor)
        stmt = stmt.where(
            or_(ApiKey.created_at < ts, and_(ApiKey.created_at == ts, ApiKey.id < cid))
        )
    rows = list(await db.scalars(stmt.limit(limit + 1)))
    has_more = len(rows) > limit
    items = rows[:limit]
    next_cursor = encode_cursor(items[-1].created_at, items[-1].id) if has_more and items else None
    return CursorPage(
        items=[
            ApiKeyOut(
                id=k.id,
                name=k.name,
                key_prefix=k.key_prefix,
                scopes=k.scopes,
                site_ids=k.site_ids,
                expires_at=k.expires_at,
                revoked_at=k.revoked_at,
                created_at=k.created_at,
            )
            for k in items
        ],
        next_cursor=next_cursor,
        has_more=has_more,
    )


@router.post("/api-keys", response_model=ApiKeyCreatedOut, status_code=201)
async def create_api_key(
    body: ApiKeyCreate,
    request: Request,
    principal: Principal = Depends(require_permission("platform:apikey:write")),
    db: AsyncSession = Depends(get_db),
) -> ApiKeyCreatedOut:
    raw_key = f"grk_{generate_opaque_token(24)}"
    created_by = UUID(principal.actor_id) if principal.actor_type == "user" else None
    api_key = ApiKey(
        name=body.name,
        key_prefix=raw_key[:12],
        key_hash=hash_token(raw_key),
        scopes=body.scopes,
        site_ids=[str(s) for s in body.site_ids] if body.site_ids is not None else None,
        expires_at=body.expires_at,
        created_by=created_by,
    )
    db.add(api_key)
    await db.flush()
    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="admin.apikey_created",
        resource_type="api_key",
        resource_id=str(api_key.id),
        request=request,
        details={"name": api_key.name, "scopes": body.scopes},
    )
    await db.commit()
    return ApiKeyCreatedOut(
        id=api_key.id,
        name=api_key.name,
        key_prefix=api_key.key_prefix,
        scopes=api_key.scopes,
        site_ids=api_key.site_ids,
        expires_at=api_key.expires_at,
        revoked_at=api_key.revoked_at,
        created_at=api_key.created_at,
        raw_key=raw_key,
    )


@router.delete("/api-keys/{key_id}", status_code=204)
async def revoke_api_key(
    key_id: UUID,
    request: Request,
    principal: Principal = Depends(require_permission("platform:apikey:write")),
    db: AsyncSession = Depends(get_db),
) -> None:
    api_key = await db.get(ApiKey, key_id)
    if api_key is None:
        raise HTTPException(status_code=404, detail="API key not found")
    if api_key.revoked_at is None:
        api_key.revoked_at = datetime.now(UTC)
    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="admin.apikey_revoked",
        resource_type="api_key",
        resource_id=str(key_id),
        request=request,
    )
    await db.commit()


# ---------- Audit Logs ----------
@router.get("/audit-logs", response_model=CursorPage[AuditLogOut])
async def list_audit_logs(
    action: str | None = None,
    actor_id: str | None = None,
    site_id: UUID | None = None,
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    _: Principal = Depends(require_permission("platform:audit:read")),
    db: AsyncSession = Depends(get_db),
) -> CursorPage[AuditLogOut]:
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if actor_id:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
    if site_id:
        stmt = stmt.where(AuditLog.site_id == site_id)
    if cursor:
        ts, cid = decode_cursor(cursor)
        stmt = stmt.where(
            or_(AuditLog.created_at < ts, and_(AuditLog.created_at == ts, AuditLog.id < cid))
        )
    rows = list(await db.scalars(stmt.limit(limit + 1)))
    has_more = len(rows) > limit
    items = rows[:limit]
    next_cursor = encode_cursor(items[-1].created_at, items[-1].id) if has_more and items else None
    return CursorPage(
        items=[
            AuditLogOut(
                id=a.id,
                actor_type=a.actor_type,
                actor_id=a.actor_id,
                action=a.action,
                resource_type=a.resource_type,
                resource_id=a.resource_id,
                site_id=a.site_id,
                ip_address=a.ip_address,
                user_agent=a.user_agent,
                details=a.details,
                created_at=a.created_at,
            )
            for a in items
        ],
        next_cursor=next_cursor,
        has_more=has_more,
    )
