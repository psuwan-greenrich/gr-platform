import hmac
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
import jwt
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import check_db_ready, dispose_engine, get_db
from app.models import Device, DeviceStatus, DeviceType, Site
from app.schemas import (
    DeviceCreate,
    DeviceOut,
    DeviceTypeCreate,
    DeviceTypeOut,
    DeviceUpdate,
    DiscoveredDeviceOut,
    LoginRequest,
    LoginResponse,
    MeOut,
    ProjectCreate,
    ProjectOut,
    ScanRegisterItem,
    ScanRegisterResponse,
)

_IDENT_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await dispose_engine()


def _safe_table() -> str:
    table = get_settings().telemetry_table.strip()
    if not _IDENT_RE.match(table):
        raise HTTPException(status_code=500, detail="Invalid telemetry table name")
    return table


def _parse_topic(topic: str) -> tuple[str, str]:
    parts = [p for p in topic.split("/") if p]
    if len(parts) >= 2:
        return parts[0], parts[1]
    return "default", topic or "DEVICE-01"


def _device_out(d: Device) -> DeviceOut:
    st = d.status_row
    return DeviceOut(
        id=d.id,
        site_id=d.site_id,
        site_key=d.site.site_key if d.site else "",
        site_name=d.site.name if d.site else "",
        device_type_id=d.device_type_id,
        device_type_code=d.device_type.code if d.device_type else "",
        device_type_name=d.device_type.name if d.device_type else "",
        category=d.device_type.category if d.device_type else "UNKNOWN",
        device_key=d.device_key,
        name=d.name,
        mqtt_topic=d.mqtt_topic,
        serial_number=d.serial_number,
        firmware=d.firmware,
        is_enabled=d.is_enabled,
        status=st.status if st else "OFFLINE",
        last_seen_at=st.last_seen_at if st else None,
        metadata=d.metadata_json,
        created_at=d.created_at,
    )


def _issue_token(*, username: str, is_superuser: bool, user_type: str) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": username,
        "username": username,
        "is_superuser": is_superuser,
        "user_type": user_type,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=settings.jwt_ttl_seconds)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


async def get_current_caller(request: Request) -> MeOut:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Authentication required")
    token = auth[7:].strip()
    try:
        claims = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"])
        return MeOut(
            username=str(claims["username"]),
            is_superuser=bool(claims.get("is_superuser", False)),
            user_type=str(claims.get("user_type", "greenrich")),
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired token") from exc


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
    async def login(body: LoginRequest) -> LoginResponse:
        uname = body.username.strip().lower()
        verified = False
        is_su = False
        utype = "greenrich"

        if settings.users_auth_url:
            try:
                async with httpx.AsyncClient(timeout=3.0) as client:
                    vr = await client.post(
                        f"{settings.users_auth_url.rstrip('/')}/api/v1/auth/verify",
                        json={"username": uname, "password": body.password},
                    )
                if vr.status_code == 200 and vr.json().get("valid"):
                    vdata = vr.json()
                    verified = True
                    is_su = bool(vdata.get("is_superuser", False))
                    utype = str(vdata.get("user_type", "greenrich"))
                    uname = str(vdata.get("username", uname))
            except httpx.HTTPError:
                pass

        if not verified:
            ok_user = hmac.compare_digest(uname, settings.fallback_admin_username.lower())
            ok_pass = hmac.compare_digest(body.password, settings.fallback_admin_password)
            if ok_user and ok_pass:
                verified = True
                is_su = True
                utype = "greenrich"

        if not verified:
            raise HTTPException(status_code=401, detail="Invalid credentials")

        token = _issue_token(username=uname, is_superuser=is_su, user_type=utype)
        return LoginResponse(access_token=token, expires_in=settings.jwt_ttl_seconds)

    @api.get("/auth/me", response_model=MeOut)
    async def me(caller: MeOut = Depends(get_current_caller)) -> MeOut:
        return caller

    # ---------- Projects (app.sites) ----------
    @api.get("/projects", response_model=list[ProjectOut])
    async def list_projects(
        _: MeOut = Depends(get_current_caller),
        db: AsyncSession = Depends(get_db),
    ) -> list[ProjectOut]:
        sites = list(await db.scalars(select(Site).order_by(Site.name)))
        counts_rows = await db.execute(
            select(Device.site_id, func.count(Device.id)).group_by(Device.site_id)
        )
        counts = {row[0]: int(row[1]) for row in counts_rows}
        return [
            ProjectOut(
                id=s.id,
                code=s.code,
                site_key=s.site_key,
                name=s.name,
                site_type=s.site_type,
                capacity_kw=s.capacity_kw,
                province=s.province,
                device_count=counts.get(s.id, 0),
                created_at=s.created_at,
            )
            for s in sites
        ]

    @api.post("/projects", response_model=ProjectOut, status_code=201)
    async def create_project(
        body: ProjectCreate,
        _: MeOut = Depends(get_current_caller),
        db: AsyncSession = Depends(get_db),
    ) -> ProjectOut:
        existing = await db.scalar(
            select(Site).where((Site.code == body.code) | (Site.site_key == body.site_key))
        )
        if existing is not None:
            raise HTTPException(status_code=409, detail="Project code or site_key already exists")
        site = Site(**body.model_dump())
        db.add(site)
        await db.commit()
        await db.refresh(site)
        return ProjectOut(
            id=site.id,
            code=site.code,
            site_key=site.site_key,
            name=site.name,
            site_type=site.site_type,
            capacity_kw=site.capacity_kw,
            province=site.province,
            device_count=0,
            created_at=site.created_at,
        )

    # ---------- Device Types ----------
    @api.get("/device-types", response_model=list[DeviceTypeOut])
    async def list_device_types(
        _: MeOut = Depends(get_current_caller),
        db: AsyncSession = Depends(get_db),
    ) -> list[DeviceTypeOut]:
        rows = list(
            await db.scalars(select(DeviceType).order_by(DeviceType.category, DeviceType.name))
        )
        return [
            DeviceTypeOut(
                id=dt.id,
                code=dt.code,
                name=dt.name,
                category=dt.category,
                description=dt.description,
            )
            for dt in rows
        ]

    @api.post("/device-types", response_model=DeviceTypeOut, status_code=201)
    async def create_device_type(
        body: DeviceTypeCreate,
        _: MeOut = Depends(get_current_caller),
        db: AsyncSession = Depends(get_db),
    ) -> DeviceTypeOut:
        if await db.scalar(select(DeviceType).where(DeviceType.code == body.code)) is not None:
            raise HTTPException(status_code=409, detail="Device type code already exists")
        dt = DeviceType(**body.model_dump())
        db.add(dt)
        await db.commit()
        await db.refresh(dt)
        return DeviceTypeOut(
            id=dt.id,
            code=dt.code,
            name=dt.name,
            category=dt.category,
            description=dt.description,
        )

    # ---------- Devices CRUD ----------
    @api.get("/devices", response_model=list[DeviceOut])
    async def list_devices(
        site_id: UUID | None = None,
        category: str | None = None,
        _: MeOut = Depends(get_current_caller),
        db: AsyncSession = Depends(get_db),
    ) -> list[DeviceOut]:
        stmt = select(Device).order_by(Device.created_at.desc())
        if site_id is not None:
            stmt = stmt.where(Device.site_id == site_id)
        rows = list(await db.scalars(stmt))
        if category:
            rows = [d for d in rows if d.device_type and d.device_type.category == category]
        return [_device_out(d) for d in rows]

    @api.post("/devices", response_model=DeviceOut, status_code=201)
    async def create_device(
        body: DeviceCreate,
        _: MeOut = Depends(get_current_caller),
        db: AsyncSession = Depends(get_db),
    ) -> DeviceOut:
        site = await db.get(Site, body.site_id)
        if site is None:
            raise HTTPException(status_code=404, detail="Project/site not found")
        if await db.get(DeviceType, body.device_type_id) is None:
            raise HTTPException(status_code=404, detail="Device type not found")
        existing = await db.scalar(
            select(Device).where(
                Device.site_id == body.site_id,
                Device.device_key == body.device_key,
            )
        )
        if existing is not None:
            raise HTTPException(status_code=409, detail="Device key already exists in project")

        topic = body.mqtt_topic or f"{site.site_key}/{body.device_key}"
        dev = Device(
            site_id=body.site_id,
            device_type_id=body.device_type_id,
            device_key=body.device_key,
            name=body.name,
            mqtt_topic=topic,
            serial_number=body.serial_number,
            firmware=body.firmware,
            is_enabled=body.is_enabled,
            metadata_json=body.metadata,
            status_row=DeviceStatus(status="OFFLINE"),
        )
        db.add(dev)
        await db.commit()
        await db.refresh(dev)
        return _device_out(dev)

    @api.patch("/devices/{device_id}", response_model=DeviceOut)
    async def update_device(
        device_id: UUID,
        body: DeviceUpdate,
        _: MeOut = Depends(get_current_caller),
        db: AsyncSession = Depends(get_db),
    ) -> DeviceOut:
        dev = await db.get(Device, device_id)
        if dev is None:
            raise HTTPException(status_code=404, detail="Device not found")
        for field in (
            "device_type_id",
            "name",
            "mqtt_topic",
            "serial_number",
            "firmware",
            "is_enabled",
        ):
            val = getattr(body, field)
            if val is not None:
                setattr(dev, field, val)
        if body.metadata is not None:
            dev.metadata_json = body.metadata
        await db.commit()
        await db.refresh(dev)
        return _device_out(dev)

    @api.delete("/devices/{device_id}", status_code=204)
    async def delete_device(
        device_id: UUID,
        _: MeOut = Depends(get_current_caller),
        db: AsyncSession = Depends(get_db),
    ) -> None:
        dev = await db.get(Device, device_id)
        if dev is None:
            raise HTTPException(status_code=404, detail="Device not found")
        await db.delete(dev)
        await db.commit()

    # ---------- Database Discovery Scanner ----------
    @api.get("/scan/unregistered", response_model=list[DiscoveredDeviceOut])
    async def scan_unregistered_devices(
        _: MeOut = Depends(get_current_caller),
        db: AsyncSession = Depends(get_db),
    ) -> list[DiscoveredDeviceOut]:
        """Scan public.mqtt_consumer for topics not yet registered in app.devices."""
        table = _safe_table()
        registered_topics = set(await db.scalars(select(Device.mqtt_topic)))
        sites_by_key = {s.site_key: s for s in await db.scalars(select(Site))}

        sql = text(
            f"""
            SELECT
                topic,
                MAX(host) AS host,
                COUNT(*)::int AS message_count,
                MAX(time) AS last_seen_at,
                (ARRAY_AGG(data_pv_power ORDER BY time DESC))[1] AS sample_pv_power,
                (ARRAY_AGG(data_inverter_temperature ORDER BY time DESC))[1] AS sample_inverter_temp
            FROM {table}
            WHERE topic IS NOT NULL AND topic <> ''
            GROUP BY topic
            ORDER BY MAX(time) DESC
            LIMIT 500
            """
        )
        try:
            rows = (await db.execute(sql)).mappings().all()
        except Exception:
            # If mqtt_consumer does not exist yet or lacks optional columns, try minimal scan.
            try:
                fallback_sql = text(
                    f"""
                    SELECT
                        topic,
                        MAX(host) AS host,
                        COUNT(*)::int AS message_count,
                        MAX(time) AS last_seen_at
                    FROM {table}
                    WHERE topic IS NOT NULL AND topic <> ''
                    GROUP BY topic
                    ORDER BY MAX(time) DESC
                    LIMIT 500
                    """
                )
                rows = (await db.execute(fallback_sql)).mappings().all()
            except Exception:
                return []

        discovered: list[DiscoveredDeviceOut] = []
        for row in rows:
            topic = str(row["topic"])
            if topic in registered_topics:
                continue
            site_key, device_key = _parse_topic(topic)
            matched_site = sites_by_key.get(site_key)
            pv_val = row.get("sample_pv_power")
            temp_val = row.get("sample_inverter_temp")
            suggested_type = (
                "solar_pump_inverter"
                if (pv_val is not None or temp_val is not None)
                else "iiot_gateway"
            )
            discovered.append(
                DiscoveredDeviceOut(
                    mqtt_topic=topic,
                    suggested_site_key=site_key,
                    suggested_device_key=device_key,
                    existing_site_id=matched_site.id if matched_site else None,
                    existing_site_name=matched_site.name if matched_site else None,
                    host=row.get("host"),
                    message_count=int(row["message_count"]),
                    last_seen_at=row["last_seen_at"],
                    suggested_type_code=suggested_type,
                    sample_pv_power=float(pv_val) if pv_val is not None else None,
                    sample_inverter_temp=float(temp_val) if temp_val is not None else None,
                )
            )
        return discovered

    @api.post("/scan/register", response_model=ScanRegisterResponse, status_code=201)
    async def register_scanned_devices(
        items: list[ScanRegisterItem],
        _: MeOut = Depends(get_current_caller),
        db: AsyncSession = Depends(get_db),
    ) -> ScanRegisterResponse:
        """Adopt/register scanned database devices into projects."""
        if not items:
            return ScanRegisterResponse(registered_count=0, devices=[])

        table = _safe_table()
        now = datetime.now(UTC)
        created_devices: list[Device] = []

        for item in items:
            if await db.get(DeviceType, item.device_type_id) is None:
                raise HTTPException(status_code=404, detail="Device type not found")

            site: Site | None = None
            if item.site_id is not None:
                site = await db.get(Site, item.site_id)
                if site is None:
                    raise HTTPException(status_code=404, detail="Target project/site not found")
            else:
                parsed_sk, _unused = _parse_topic(item.mqtt_topic)
                sk = (item.site_key or parsed_sk).strip()
                site = await db.scalar(select(Site).where(Site.site_key == sk))
                if site is None:
                    if not item.auto_create_site:
                        raise HTTPException(
                            status_code=404,
                            detail=f"Project with site_key '{sk}' not found",
                        )
                    default_name = f"{sk.replace('-', ' ').replace('_', ' ').title()} Project"
                    site_name = item.site_name or default_name
                    site = Site(
                        code=f"PRJ-{sk.upper()[:24]}",
                        site_key=sk,
                        name=site_name,
                    )
                    db.add(site)
                    await db.flush()

            existing = await db.scalar(
                select(Device).where(
                    (Device.mqtt_topic == item.mqtt_topic)
                    | ((Device.site_id == site.id) & (Device.device_key == item.device_key))
                )
            )
            if existing is not None:
                continue

            last_seen: datetime | None = None
            try:
                last_seen = await db.scalar(
                    text(f"SELECT MAX(time) FROM {table} WHERE topic = :topic"),
                    {"topic": item.mqtt_topic},
                )
            except Exception:
                last_seen = None

            status = "OFFLINE"
            if (
                isinstance(last_seen, datetime)
                and (now - last_seen).total_seconds() <= settings.offline_threshold_seconds
            ):
                status = "ONLINE"

            dev = Device(
                site_id=site.id,
                device_type_id=item.device_type_id,
                device_key=item.device_key,
                name=item.name,
                mqtt_topic=item.mqtt_topic,
                serial_number=item.serial_number,
                firmware=item.firmware,
                is_enabled=True,
                status_row=DeviceStatus(
                    status=status,
                    last_seen_at=last_seen,
                    last_topic=item.mqtt_topic,
                ),
            )
            db.add(dev)
            await db.flush()
            await db.refresh(dev)
            created_devices.append(dev)

        await db.commit()
        return ScanRegisterResponse(
            registered_count=len(created_devices),
            devices=[_device_out(d) for d in created_devices],
        )

    app.include_router(api)
    return app


app = create_app()
