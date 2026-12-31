from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import check_db_ready, dispose_engine, get_db
from app.models import (
    AuditLog,
    Customer,
    OwnerCustomerAssignment,
    OwnerSystemAssignment,
    Permission,
    ProductSystem,
    Project,
    ProjectMembership,
    Role,
    User,
)
from app.schemas import (
    AccessCheckRequest,
    AccessCheckResponse,
    AuditLogOut,
    CustomerCreate,
    CustomerOut,
    CustomerUpdate,
    LoginRequest,
    LoginResponse,
    OwnerCustomerAssignmentIn,
    OwnerCustomerAssignmentOut,
    OwnerSystemAssignmentIn,
    OwnerSystemAssignmentOut,
    PermissionOut,
    ProjectCreate,
    ProjectMemberIn,
    ProjectMemberOut,
    ProjectOut,
    ProjectUpdate,
    RoleCreate,
    RoleOut,
    RoleUpdate,
    SystemCreate,
    SystemOut,
    SystemUpdate,
    UserCreate,
    UserOut,
    UserUpdate,
    VerifyCredentialsRequest,
    VerifyCredentialsResponse,
)
from app.security import create_access_token, decode_access_token, hash_password, verify_password

_DUMMY_HASH = hash_password("greenrich-dummy-password-for-timing")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await dispose_engine()


def _effective_perms(role: Role, granted: list[str], denied: list[str]) -> list[str]:
    base = {p.code for p in role.permissions}
    base.update(granted or [])
    base.difference_update(denied or [])
    return sorted(base)


async def _audit(
    db: AsyncSession,
    *,
    actor: str,
    action: str,
    target_type: str,
    target_id: str = "",
    details: dict[str, Any] | None = None,
) -> None:
    db.add(
        AuditLog(
            actor_username=actor,
            action=action,
            target_type=target_type,
            target_id=target_id,
            details=details or {},
        )
    )


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Authentication required")
    token = auth[7:].strip()
    try:
        claims = decode_access_token(token)
        user_id = UUID(str(claims["sub"]))
    except (jwt.PyJWTError, ValueError) as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired token") from exc

    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Inactive or unknown user")
    return user


async def require_admin_user(user: User = Depends(get_current_user)) -> User:
    if not user.is_superuser and user.user_type != "greenrich":
        raise HTTPException(status_code=403, detail="GreenRich administrator access required")
    return user


def _user_out(u: User) -> UserOut:
    return UserOut(
        id=u.id,
        username=u.username,
        email=u.email,
        full_name=u.full_name,
        user_type=u.user_type,
        customer_id=u.customer_id,
        customer_name=u.customer.name if u.customer else None,
        job_title=u.job_title,
        is_active=u.is_active,
        is_superuser=u.is_superuser,
        created_at=u.created_at,
    )


def _sys_out(s: ProductSystem) -> SystemOut:
    return SystemOut(
        id=s.id,
        code=s.code,
        name=s.name,
        description=s.description,
        service_url=s.service_url,
        is_active=s.is_active,
        created_at=s.created_at,
    )


def _role_out(r: Role) -> RoleOut:
    return RoleOut(
        id=r.id,
        name=r.name,
        scope=r.scope,
        description=r.description,
        permissions=sorted(p.code for p in r.permissions),
        created_at=r.created_at,
    )


def _owner_assign_out(a: OwnerSystemAssignment) -> OwnerSystemAssignmentOut:
    return OwnerSystemAssignmentOut(
        id=a.id,
        user_id=a.user_id,
        username=a.user.username,
        full_name=a.user.full_name,
        system_id=a.system_id,
        system_code=a.system.code,
        system_name=a.system.name,
        role_id=a.role_id,
        role_name=a.role.name,
        granted_permissions=a.granted_permissions,
        denied_permissions=a.denied_permissions,
        effective_permissions=_effective_perms(
            a.role, a.granted_permissions, a.denied_permissions
        ),
        assigned_by=a.assigned_by,
        created_at=a.created_at,
    )


def _owner_cust_out(a: OwnerCustomerAssignment) -> OwnerCustomerAssignmentOut:
    return OwnerCustomerAssignmentOut(
        id=a.id,
        user_id=a.user_id,
        username=a.user.username,
        full_name=a.user.full_name,
        customer_id=a.customer_id,
        customer_code=a.customer.code,
        customer_name=a.customer.name,
        role_id=a.role_id,
        role_name=a.role.name,
        granted_permissions=a.granted_permissions,
        denied_permissions=a.denied_permissions,
        effective_permissions=_effective_perms(
            a.role, a.granted_permissions, a.denied_permissions
        ),
        assigned_by=a.assigned_by,
        created_at=a.created_at,
    )


def _customer_out(c: Customer) -> CustomerOut:
    return CustomerOut(
        id=c.id,
        code=c.code,
        name=c.name,
        contact_email=c.contact_email,
        contact_phone=c.contact_phone,
        is_active=c.is_active,
        created_at=c.created_at,
    )


def _project_out(p: Project) -> ProjectOut:
    return ProjectOut(
        id=p.id,
        customer_id=p.customer_id,
        customer_name=p.customer.name if p.customer else "",
        code=p.code,
        site_key=p.site_key,
        name=p.name,
        location=p.location,
        system_codes=p.system_codes,
        is_active=p.is_active,
        created_at=p.created_at,
    )


def _project_member_out(m: ProjectMembership) -> ProjectMemberOut:
    return ProjectMemberOut(
        id=m.id,
        project_id=m.project_id,
        project_name=m.project.name,
        project_code=m.project.code,
        user_id=m.user_id,
        username=m.user.username,
        full_name=m.user.full_name,
        user_type=m.user.user_type,
        role_id=m.role_id,
        role_name=m.role.name,
        granted_permissions=m.granted_permissions,
        denied_permissions=m.denied_permissions,
        effective_permissions=_effective_perms(
            m.role, m.granted_permissions, m.denied_permissions
        ),
        assigned_by=m.assigned_by,
        created_at=m.created_at,
    )


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health/live")
    async def health_live() -> dict[str, str]:
        return {"status": "ok", "timestamp": datetime.now(UTC).isoformat()}

    @app.get("/health/ready")
    async def health_ready() -> dict[str, str]:
        if not await check_db_ready():
            raise HTTPException(status_code=503, detail="Database unavailable")
        return {"status": "ready", "timestamp": datetime.now(UTC).isoformat()}

    api = APIRouter(prefix="/api/v1")

    # ---------- Auth ----------
    @api.post("/auth/login", response_model=LoginResponse)
    async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)) -> LoginResponse:
        ident = body.username.strip().lower()
        user = await db.scalar(
            select(User).where((User.username == ident) | (User.email == ident))
        )
        ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
        if not ok or user is None or not user.is_active:
            raise HTTPException(status_code=401, detail="Invalid username or password")
        token = create_access_token(
            user_id=str(user.id),
            username=user.username,
            user_type=user.user_type,
            is_superuser=user.is_superuser,
        )
        return LoginResponse(access_token=token, expires_in=settings.jwt_ttl_seconds)

    @api.post("/auth/verify", response_model=VerifyCredentialsResponse)
    async def verify_credentials(
        body: VerifyCredentialsRequest,
        db: AsyncSession = Depends(get_db),
    ) -> VerifyCredentialsResponse:
        """Verify credentials and return permissions and site_keys for downstream services."""
        ident = body.username.strip().lower()
        user = await db.scalar(
            select(User).where((User.username == ident) | (User.email == ident))
        )
        ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
        if not ok or user is None or not user.is_active:
            return VerifyCredentialsResponse(valid=False)

        if user.is_superuser:
            all_perms = sorted(p.code for p in await db.scalars(select(Permission)))
            return VerifyCredentialsResponse(
                valid=True,
                user_id=user.id,
                username=user.username,
                email=user.email,
                full_name=user.full_name,
                user_type=user.user_type,
                is_superuser=True,
                permissions=all_perms,
                site_keys=[],
            )

        perms: set[str] = set()
        site_keys: set[str] = set()

        if user.user_type == "greenrich":
            sys_stmt = select(OwnerSystemAssignment).where(
                OwnerSystemAssignment.user_id == user.id
            )
            for a in await db.scalars(sys_stmt):
                if body.system_code and a.system.code != body.system_code:
                    continue
                perms.update(_effective_perms(a.role, a.granted_permissions, a.denied_permissions))

            cust_stmt = select(OwnerCustomerAssignment).where(
                OwnerCustomerAssignment.user_id == user.id
            )
            for ca in await db.scalars(cust_stmt):
                perms.update(
                    _effective_perms(ca.role, ca.granted_permissions, ca.denied_permissions)
                )
                proj_rows = await db.scalars(
                    select(Project).where(Project.customer_id == ca.customer_id)
                )
                for p in proj_rows:
                    site_keys.add(p.site_key)

        mem_stmt = select(ProjectMembership).where(ProjectMembership.user_id == user.id)
        for m in await db.scalars(mem_stmt):
            perms.update(_effective_perms(m.role, m.granted_permissions, m.denied_permissions))
            site_keys.add(m.project.site_key)

        return VerifyCredentialsResponse(
            valid=True,
            user_id=user.id,
            username=user.username,
            email=user.email,
            full_name=user.full_name,
            user_type=user.user_type,
            is_superuser=False,
            permissions=sorted(perms),
            site_keys=sorted(site_keys),
        )

    @api.get("/auth/me", response_model=UserOut)
    async def me(user: User = Depends(get_current_user)) -> UserOut:
        return _user_out(user)

    # ---------- Roles & Permissions ----------
    @api.get("/permissions", response_model=list[PermissionOut])
    async def list_permissions(
        _: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> list[PermissionOut]:
        rows = list(await db.scalars(select(Permission).order_by(Permission.code)))
        return [
            PermissionOut(
                id=p.id, code=p.code, system_code=p.system_code, description=p.description
            )
            for p in rows
        ]

    @api.get("/roles", response_model=list[RoleOut])
    async def list_roles(
        scope: str | None = None,
        _: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> list[RoleOut]:
        stmt = select(Role).order_by(Role.name)
        if scope in {"owner", "project"}:
            stmt = stmt.where(Role.scope.in_([scope, "both"]))
        rows = list(await db.scalars(stmt))
        return [_role_out(r) for r in rows]

    @api.post("/roles", response_model=RoleOut, status_code=201)
    async def create_role(
        body: RoleCreate,
        actor: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> RoleOut:
        if await db.scalar(select(Role).where(Role.name == body.name)) is not None:
            raise HTTPException(status_code=409, detail="Role already exists")
        perms = list(
            await db.scalars(select(Permission).where(Permission.code.in_(body.permissions)))
        )
        if len(perms) != len(set(body.permissions)):
            raise HTTPException(status_code=400, detail="One or more permissions do not exist")
        role = Role(
            name=body.name,
            scope=body.scope,
            description=body.description,
            permissions=perms,
        )
        db.add(role)
        await _audit(
            db,
            actor=actor.username,
            action="role.created",
            target_type="role",
            target_id=role.name,
            details={"scope": role.scope, "permissions": body.permissions},
        )
        await db.commit()
        await db.refresh(role)
        return _role_out(role)

    @api.patch("/roles/{role_id}", response_model=RoleOut)
    async def update_role(
        role_id: UUID,
        body: RoleUpdate,
        actor: User = Depends(require_admin_user),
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
        await _audit(
            db,
            actor=actor.username,
            action="role.updated",
            target_type="role",
            target_id=role.name,
        )
        await db.commit()
        await db.refresh(role)
        return _role_out(role)

    # ---------- PART 1: The GreenRich (Owner Users, Systems & System RBAC) ----------
    @api.get("/greenrich/users", response_model=list[UserOut])
    async def list_greenrich_users(
        _: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> list[UserOut]:
        rows = list(
            await db.scalars(
                select(User).where(User.user_type == "greenrich").order_by(User.username)
            )
        )
        return [_user_out(u) for u in rows]

    @api.post("/users", response_model=UserOut, status_code=201)
    async def create_user(
        body: UserCreate,
        actor: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> UserOut:
        uname = body.username.strip().lower()
        email = body.email.strip().lower()
        if (
            await db.scalar(select(User).where((User.username == uname) | (User.email == email)))
            is not None
        ):
            raise HTTPException(status_code=409, detail="Username or email already exists")
        if body.user_type == "customer" and body.customer_id is None:
            raise HTTPException(status_code=422, detail="Customer users must belong to a customer")
        if body.customer_id is not None and await db.get(Customer, body.customer_id) is None:
            raise HTTPException(status_code=404, detail="Customer not found")

        if body.is_superuser:
            raise HTTPException(
                status_code=403,
                detail="Only 'psuwan' (Thanos) may hold highest-level superuser status",
            )

        user = User(
            username=uname,
            email=email,
            full_name=body.full_name,
            password_hash=hash_password(body.password),
            user_type=body.user_type,
            customer_id=body.customer_id if body.user_type == "customer" else None,
            job_title=body.job_title,
            is_active=body.is_active,
            is_superuser=False,
        )
        db.add(user)
        await db.flush()
        await _audit(
            db,
            actor=actor.username,
            action="user.created",
            target_type="user",
            target_id=str(user.id),
            details={"username": user.username, "user_type": user.user_type},
        )
        await db.commit()
        await db.refresh(user)
        return _user_out(user)

    @api.patch("/users/{user_id}", response_model=UserOut)
    async def update_user(
        user_id: UUID,
        body: UserUpdate,
        actor: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> UserOut:
        user = await db.get(User, user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="User not found")
        if user.is_superuser:
            raise HTTPException(status_code=403, detail="Thanos ('psuwan') cannot be deleted")
        if body.email is not None:
            user.email = body.email.strip().lower()
        if body.full_name is not None:
            user.full_name = body.full_name
        if body.password is not None:
            user.password_hash = hash_password(body.password)
        if body.customer_id is not None:
            user.customer_id = body.customer_id
        if body.job_title is not None:
            user.job_title = body.job_title
        if body.is_active is not None:
            if user.is_superuser and not body.is_active:
                raise HTTPException(
                    status_code=403, detail="Thanos ('psuwan') cannot be deactivated"
                )
            user.is_active = body.is_active
        if body.is_superuser is not None and body.is_superuser != user.is_superuser:
            raise HTTPException(
                status_code=403,
                detail="Only 'psuwan' (Thanos) may hold highest-level superuser status",
            )
        await _audit(
            db,
            actor=actor.username,
            action="user.updated",
            target_type="user",
            target_id=str(user.id),
        )
        await db.commit()
        await db.refresh(user)
        return _user_out(user)

    @api.delete("/users/{user_id}", status_code=204)
    async def delete_user(
        user_id: UUID,
        actor: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> None:
        user = await db.get(User, user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="User not found")
        if user.is_superuser:
            raise HTTPException(status_code=403, detail="Thanos ('psuwan') cannot be deleted")
        await db.delete(user)
        await _audit(
            db,
            actor=actor.username,
            action="user.deleted",
            target_type="user",
            target_id=str(user_id),
        )
        await db.commit()

    @api.get("/greenrich/systems", response_model=list[SystemOut])
    async def list_systems(
        _: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> list[SystemOut]:
        rows = list(await db.scalars(select(ProductSystem).order_by(ProductSystem.code)))
        return [_sys_out(s) for s in rows]

    @api.post("/greenrich/systems", response_model=SystemOut, status_code=201)
    async def create_system(
        body: SystemCreate,
        actor: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> SystemOut:
        existing_sys = await db.scalar(
            select(ProductSystem).where(ProductSystem.code == body.code)
        )
        if existing_sys is not None:
            raise HTTPException(status_code=409, detail="System code already exists")
        sys_obj = ProductSystem(**body.model_dump())
        db.add(sys_obj)
        await db.flush()
        await _audit(
            db,
            actor=actor.username,
            action="system.created",
            target_type="system",
            target_id=sys_obj.code,
        )
        await db.commit()
        await db.refresh(sys_obj)
        return _sys_out(sys_obj)

    @api.patch("/greenrich/systems/{system_id}", response_model=SystemOut)
    async def update_system(
        system_id: UUID,
        body: SystemUpdate,
        actor: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> SystemOut:
        sys_obj = await db.get(ProductSystem, system_id)
        if sys_obj is None:
            raise HTTPException(status_code=404, detail="System not found")
        for field in ("name", "description", "service_url", "is_active"):
            val = getattr(body, field)
            if val is not None:
                setattr(sys_obj, field, val)
        await _audit(
            db,
            actor=actor.username,
            action="system.updated",
            target_type="system",
            target_id=sys_obj.code,
        )
        await db.commit()
        await db.refresh(sys_obj)
        return _sys_out(sys_obj)

    @api.get("/greenrich/assignments", response_model=list[OwnerSystemAssignmentOut])
    async def list_owner_assignments(
        user_id: UUID | None = None,
        system_id: UUID | None = None,
        _: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> list[OwnerSystemAssignmentOut]:
        stmt = select(OwnerSystemAssignment).order_by(OwnerSystemAssignment.created_at.desc())
        if user_id is not None:
            stmt = stmt.where(OwnerSystemAssignment.user_id == user_id)
        if system_id is not None:
            stmt = stmt.where(OwnerSystemAssignment.system_id == system_id)
        rows = list(await db.scalars(stmt))
        return [_owner_assign_out(a) for a in rows]

    @api.post("/greenrich/assignments", response_model=OwnerSystemAssignmentOut, status_code=201)
    async def upsert_owner_assignment(
        body: OwnerSystemAssignmentIn,
        actor: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> OwnerSystemAssignmentOut:
        user = await db.get(User, body.user_id)
        if user is None or user.user_type != "greenrich":
            raise HTTPException(status_code=404, detail="GreenRich owner user not found")
        if await db.get(ProductSystem, body.system_id) is None:
            raise HTTPException(status_code=404, detail="System not found")
        role = await db.get(Role, body.role_id)
        if role is None:
            raise HTTPException(status_code=404, detail="Role not found")

        existing = await db.scalar(
            select(OwnerSystemAssignment).where(
                OwnerSystemAssignment.user_id == body.user_id,
                OwnerSystemAssignment.system_id == body.system_id,
            )
        )
        if existing is not None:
            existing.role_id = body.role_id
            existing.granted_permissions = body.granted_permissions
            existing.denied_permissions = body.denied_permissions
            existing.assigned_by = actor.username
            assignment = existing
        else:
            assignment = OwnerSystemAssignment(
                user_id=body.user_id,
                system_id=body.system_id,
                role_id=body.role_id,
                granted_permissions=body.granted_permissions,
                denied_permissions=body.denied_permissions,
                assigned_by=actor.username,
            )
            db.add(assignment)
        await db.flush()
        await _audit(
            db,
            actor=actor.username,
            action="greenrich.system_rbac_assigned",
            target_type="owner_assignment",
            target_id=str(assignment.id),
            details={"user": user.username, "role": role.name},
        )
        await db.commit()
        await db.refresh(assignment)
        return _owner_assign_out(assignment)

    @api.delete("/greenrich/assignments/{assignment_id}", status_code=204)
    async def delete_owner_assignment(
        assignment_id: UUID,
        actor: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> None:
        assignment = await db.get(OwnerSystemAssignment, assignment_id)
        if assignment is None:
            raise HTTPException(status_code=404, detail="Assignment not found")
        await db.delete(assignment)
        await _audit(
            db,
            actor=actor.username,
            action="greenrich.system_rbac_removed",
            target_type="owner_assignment",
            target_id=str(assignment_id),
        )
        await db.commit()

    @api.get("/greenrich/customer-assignments", response_model=list[OwnerCustomerAssignmentOut])
    async def list_owner_customer_assignments(
        user_id: UUID | None = None,
        customer_id: UUID | None = None,
        _: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> list[OwnerCustomerAssignmentOut]:
        stmt = select(OwnerCustomerAssignment).order_by(
            OwnerCustomerAssignment.created_at.desc()
        )
        if user_id is not None:
            stmt = stmt.where(OwnerCustomerAssignment.user_id == user_id)
        if customer_id is not None:
            stmt = stmt.where(OwnerCustomerAssignment.customer_id == customer_id)
        rows = list(await db.scalars(stmt))
        return [_owner_cust_out(a) for a in rows]

    @api.post(
        "/greenrich/customer-assignments",
        response_model=OwnerCustomerAssignmentOut,
        status_code=201,
    )
    async def upsert_owner_customer_assignment(
        body: OwnerCustomerAssignmentIn,
        actor: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> OwnerCustomerAssignmentOut:
        user = await db.get(User, body.user_id)
        if user is None or user.user_type != "greenrich":
            raise HTTPException(status_code=404, detail="GreenRich owner user not found")
        cust = await db.get(Customer, body.customer_id)
        if cust is None:
            raise HTTPException(status_code=404, detail="Customer not found")
        role = await db.get(Role, body.role_id)
        if role is None:
            raise HTTPException(status_code=404, detail="Role not found")

        existing = await db.scalar(
            select(OwnerCustomerAssignment).where(
                OwnerCustomerAssignment.user_id == body.user_id,
                OwnerCustomerAssignment.customer_id == body.customer_id,
            )
        )
        if existing is not None:
            existing.role_id = body.role_id
            existing.granted_permissions = body.granted_permissions
            existing.denied_permissions = body.denied_permissions
            existing.assigned_by = actor.username
            assignment = existing
        else:
            assignment = OwnerCustomerAssignment(
                user_id=body.user_id,
                customer_id=body.customer_id,
                role_id=body.role_id,
                granted_permissions=body.granted_permissions,
                denied_permissions=body.denied_permissions,
                assigned_by=actor.username,
            )
            db.add(assignment)
        await db.flush()
        await _audit(
            db,
            actor=actor.username,
            action="greenrich.customer_rbac_assigned",
            target_type="owner_customer_assignment",
            target_id=str(assignment.id),
            details={"user": user.username, "customer": cust.code, "role": role.name},
        )
        await db.commit()
        await db.refresh(assignment)
        return _owner_cust_out(assignment)

    @api.delete("/greenrich/customer-assignments/{assignment_id}", status_code=204)
    async def delete_owner_customer_assignment(
        assignment_id: UUID,
        actor: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> None:
        assignment = await db.get(OwnerCustomerAssignment, assignment_id)
        if assignment is None:
            raise HTTPException(status_code=404, detail="Customer assignment not found")
        await db.delete(assignment)
        await _audit(
            db,
            actor=actor.username,
            action="greenrich.customer_rbac_removed",
            target_type="owner_customer_assignment",
            target_id=str(assignment_id),
        )
        await db.commit()

    # ---------- PART 2: The Customers, Projects & Per-Project RBAC ----------
    @api.get("/customers", response_model=list[CustomerOut])
    async def list_customers(
        _: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> list[CustomerOut]:
        rows = list(await db.scalars(select(Customer).order_by(Customer.name)))
        return [_customer_out(c) for c in rows]

    @api.post("/customers", response_model=CustomerOut, status_code=201)
    async def create_customer(
        body: CustomerCreate,
        actor: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> CustomerOut:
        if await db.scalar(select(Customer).where(Customer.code == body.code)) is not None:
            raise HTTPException(status_code=409, detail="Customer code already exists")
        cust = Customer(**body.model_dump())
        db.add(cust)
        await db.flush()
        await _audit(
            db,
            actor=actor.username,
            action="customer.created",
            target_type="customer",
            target_id=str(cust.id),
            details={"code": cust.code, "name": cust.name},
        )
        await db.commit()
        await db.refresh(cust)
        return _customer_out(cust)

    @api.patch("/customers/{customer_id}", response_model=CustomerOut)
    async def update_customer(
        customer_id: UUID,
        body: CustomerUpdate,
        actor: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> CustomerOut:
        cust = await db.get(Customer, customer_id)
        if cust is None:
            raise HTTPException(status_code=404, detail="Customer not found")
        for field in ("name", "contact_email", "contact_phone", "is_active"):
            val = getattr(body, field)
            if val is not None:
                setattr(cust, field, val)
        await _audit(
            db,
            actor=actor.username,
            action="customer.updated",
            target_type="customer",
            target_id=str(cust.id),
        )
        await db.commit()
        await db.refresh(cust)
        return _customer_out(cust)

    @api.delete("/customers/{customer_id}", status_code=204)
    async def delete_customer(
        customer_id: UUID,
        actor: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> None:
        cust = await db.get(Customer, customer_id)
        if cust is None:
            raise HTTPException(status_code=404, detail="Customer not found")
        await db.delete(cust)
        await _audit(
            db,
            actor=actor.username,
            action="customer.deleted",
            target_type="customer",
            target_id=str(customer_id),
        )
        await db.commit()

    @api.get("/customers/users", response_model=list[UserOut])
    async def list_customer_users(
        customer_id: UUID | None = None,
        _: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> list[UserOut]:
        stmt = select(User).where(User.user_type == "customer").order_by(User.username)
        if customer_id is not None:
            stmt = stmt.where(User.customer_id == customer_id)
        rows = list(await db.scalars(stmt))
        return [_user_out(u) for u in rows]

    @api.get("/projects", response_model=list[ProjectOut])
    async def list_projects(
        customer_id: UUID | None = None,
        _: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> list[ProjectOut]:
        stmt = select(Project).order_by(Project.name)
        if customer_id is not None:
            stmt = stmt.where(Project.customer_id == customer_id)
        rows = list(await db.scalars(stmt))
        return [_project_out(p) for p in rows]

    @api.post("/projects", response_model=ProjectOut, status_code=201)
    async def create_project(
        body: ProjectCreate,
        actor: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> ProjectOut:
        if await db.get(Customer, body.customer_id) is None:
            raise HTTPException(status_code=404, detail="Customer not found")
        existing = await db.scalar(
            select(Project).where(
                ((Project.customer_id == body.customer_id) & (Project.code == body.code))
                | (Project.site_key == body.site_key)
            )
        )
        if existing is not None:
            raise HTTPException(
                status_code=409, detail="Project code or site_key already exists"
            )
        proj = Project(**body.model_dump())
        db.add(proj)
        await db.flush()
        await _audit(
            db,
            actor=actor.username,
            action="project.created",
            target_type="project",
            target_id=str(proj.id),
            details={"code": proj.code, "site_key": proj.site_key},
        )
        await db.commit()
        await db.refresh(proj)
        return _project_out(proj)

    @api.patch("/projects/{project_id}", response_model=ProjectOut)
    async def update_project(
        project_id: UUID,
        body: ProjectUpdate,
        actor: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> ProjectOut:
        proj = await db.get(Project, project_id)
        if proj is None:
            raise HTTPException(status_code=404, detail="Project not found")
        for field in ("name", "location", "system_codes", "is_active"):
            val = getattr(body, field)
            if val is not None:
                setattr(proj, field, val)
        await _audit(
            db,
            actor=actor.username,
            action="project.updated",
            target_type="project",
            target_id=str(proj.id),
        )
        await db.commit()
        await db.refresh(proj)
        return _project_out(proj)

    @api.delete("/projects/{project_id}", status_code=204)
    async def delete_project(
        project_id: UUID,
        actor: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> None:
        proj = await db.get(Project, project_id)
        if proj is None:
            raise HTTPException(status_code=404, detail="Project not found")
        await db.delete(proj)
        await _audit(
            db,
            actor=actor.username,
            action="project.deleted",
            target_type="project",
            target_id=str(project_id),
        )
        await db.commit()

    @api.get("/projects/{project_id}/members", response_model=list[ProjectMemberOut])
    async def list_project_members(
        project_id: UUID,
        _: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> list[ProjectMemberOut]:
        if await db.get(Project, project_id) is None:
            raise HTTPException(status_code=404, detail="Project not found")
        rows = list(
            await db.scalars(
                select(ProjectMembership)
                .where(ProjectMembership.project_id == project_id)
                .order_by(ProjectMembership.created_at.desc())
            )
        )
        return [_project_member_out(m) for m in rows]

    @api.post("/projects/{project_id}/members", response_model=ProjectMemberOut, status_code=201)
    async def upsert_project_member(
        project_id: UUID,
        body: ProjectMemberIn,
        actor: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> ProjectMemberOut:
        proj = await db.get(Project, project_id)
        if proj is None:
            raise HTTPException(status_code=404, detail="Project not found")
        user = await db.get(User, body.user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="User not found")
        if user.user_type == "customer" and user.customer_id != proj.customer_id:
            raise HTTPException(
                status_code=400,
                detail="Customer user belongs to a different customer organization",
            )
        role = await db.get(Role, body.role_id)
        if role is None:
            raise HTTPException(status_code=404, detail="Role not found")

        existing = await db.scalar(
            select(ProjectMembership).where(
                ProjectMembership.project_id == project_id,
                ProjectMembership.user_id == body.user_id,
            )
        )
        if existing is not None:
            existing.role_id = body.role_id
            existing.granted_permissions = body.granted_permissions
            existing.denied_permissions = body.denied_permissions
            existing.assigned_by = actor.username
            membership = existing
        else:
            membership = ProjectMembership(
                project_id=project_id,
                user_id=body.user_id,
                role_id=body.role_id,
                granted_permissions=body.granted_permissions,
                denied_permissions=body.denied_permissions,
                assigned_by=actor.username,
            )
            db.add(membership)
        await db.flush()
        await _audit(
            db,
            actor=actor.username,
            action="project.rbac_assigned",
            target_type="project_membership",
            target_id=str(membership.id),
            details={"project": proj.code, "user": user.username, "role": role.name},
        )
        await db.commit()
        await db.refresh(membership)
        return _project_member_out(membership)

    @api.delete("/projects/{project_id}/members/{membership_id}", status_code=204)
    async def delete_project_member(
        project_id: UUID,
        membership_id: UUID,
        actor: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> None:
        m = await db.get(ProjectMembership, membership_id)
        if m is None or m.project_id != project_id:
            raise HTTPException(status_code=404, detail="Project membership not found")
        await db.delete(m)
        await _audit(
            db,
            actor=actor.username,
            action="project.rbac_removed",
            target_type="project_membership",
            target_id=str(membership_id),
        )
        await db.commit()

    # ---------- Effective Access & Audit ----------
    @api.post("/access/check", response_model=AccessCheckResponse)
    async def check_access(
        body: AccessCheckRequest,
        _: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> AccessCheckResponse:
        user = await db.get(User, body.user_id)
        if user is None or not user.is_active:
            return AccessCheckResponse(
                allowed=False, reason="User not found or inactive", effective_permissions=[]
            )
        if user.is_superuser:
            return AccessCheckResponse(
                allowed=True,
                reason="Thanos (Highest Level) — unrestricted access",
                effective_permissions=["*"],
            )

        if body.system_code and user.user_type == "greenrich":
            sys_obj = await db.scalar(
                select(ProductSystem).where(ProductSystem.code == body.system_code)
            )
            if sys_obj is None:
                return AccessCheckResponse(
                    allowed=False, reason="Unknown system", effective_permissions=[]
                )
            assign = await db.scalar(
                select(OwnerSystemAssignment).where(
                    OwnerSystemAssignment.user_id == user.id,
                    OwnerSystemAssignment.system_id == sys_obj.id,
                )
            )
            if assign is None:
                return AccessCheckResponse(
                    allowed=False,
                    reason=f"No GreenRich system assignment for '{body.system_code}'",
                    effective_permissions=[],
                )
            eff = _effective_perms(
                assign.role, assign.granted_permissions, assign.denied_permissions
            )
            allowed = body.permission in eff
            return AccessCheckResponse(
                allowed=allowed,
                reason=f"Owner role '{assign.role.name}' on system '{body.system_code}'",
                effective_permissions=eff,
            )

        if body.customer_id and user.user_type == "greenrich":
            cust_assign = await db.scalar(
                select(OwnerCustomerAssignment).where(
                    OwnerCustomerAssignment.user_id == user.id,
                    OwnerCustomerAssignment.customer_id == body.customer_id,
                )
            )
            if cust_assign is None:
                return AccessCheckResponse(
                    allowed=False,
                    reason="GreenRich owner is not assigned to this customer",
                    effective_permissions=[],
                )
            eff = _effective_perms(
                cust_assign.role,
                cust_assign.granted_permissions,
                cust_assign.denied_permissions,
            )
            return AccessCheckResponse(
                allowed=body.permission in eff,
                reason=(
                    f"Owner role '{cust_assign.role.name}' "
                    f"for customer '{cust_assign.customer.code}'"
                ),
                effective_permissions=eff,
            )

        if body.project_id:
            mem = await db.scalar(
                select(ProjectMembership).where(
                    ProjectMembership.project_id == body.project_id,
                    ProjectMembership.user_id == user.id,
                )
            )
            if mem is not None:
                eff = _effective_perms(mem.role, mem.granted_permissions, mem.denied_permissions)
                return AccessCheckResponse(
                    allowed=body.permission in eff,
                    reason=f"Project role '{mem.role.name}' on project '{mem.project.code}'",
                    effective_permissions=eff,
                )
            if user.user_type == "greenrich":
                proj = await db.get(Project, body.project_id)
                if proj is not None:
                    cust_assign = await db.scalar(
                        select(OwnerCustomerAssignment).where(
                            OwnerCustomerAssignment.user_id == user.id,
                            OwnerCustomerAssignment.customer_id == proj.customer_id,
                        )
                    )
                    if cust_assign is not None:
                        eff = _effective_perms(
                            cust_assign.role,
                            cust_assign.granted_permissions,
                            cust_assign.denied_permissions,
                        )
                        return AccessCheckResponse(
                            allowed=body.permission in eff,
                            reason=(
                                f"Owner role '{cust_assign.role.name}' "
                                f"via assigned customer '{cust_assign.customer.code}'"
                            ),
                            effective_permissions=eff,
                        )
            return AccessCheckResponse(
                allowed=False,
                reason="User has no RBAC membership on this project",
                effective_permissions=[],
            )

        return AccessCheckResponse(
            allowed=False,
            reason="Provide system_code (for GreenRich owner) or project_id (for project RBAC)",
            effective_permissions=[],
        )

    @api.get("/audit-logs", response_model=list[AuditLogOut])
    async def list_audit_logs(
        limit: int = Query(default=50, ge=1, le=200),
        _: User = Depends(require_admin_user),
        db: AsyncSession = Depends(get_db),
    ) -> list[AuditLogOut]:
        rows = list(
            await db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit))
        )
        return [
            AuditLogOut(
                id=a.id,
                actor_username=a.actor_username,
                action=a.action,
                target_type=a.target_type,
                target_id=a.target_id,
                details=a.details,
                created_at=a.created_at,
            )
            for a in rows
        ]

    app.include_router(api)
    return app


app = create_app()
