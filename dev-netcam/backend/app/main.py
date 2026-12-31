import asyncio
import logging
import secrets
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

import httpx
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from . import mediamtx, queries, users, workers
from .access import ADMIN_ID, Principal, admin_version, allowed, current_user, ensure, require_admin
from .config import settings
from .db import get_db
from .logic import HLS_FILE_RE, PATH_RE, segment_seconds, validate_limit
from .models import Camera, Event, Segment, User
from .security import hash_password, make_session, same, verify_password

logging.basicConfig(level=logging.INFO)
# httpx logs full URLs at INFO; keep query strings out of the logs.
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("surv")


@asynccontextmanager
async def lifespan(_: FastAPI):
    tasks = workers.start()
    yield
    for task in tasks:
        task.cancel()


app = FastAPI(title="4G Surveillance", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


router = APIRouter(prefix="/api/v1", dependencies=[Depends(current_user)])
# Admin-only routes use dependencies=ADMIN.
ADMIN = [Depends(require_admin)]


# ---------- login ----------
class Login(BaseModel):
    username: str
    password: str


failures: dict[str, list[float]] = {}
DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


@app.post("/api/v1/login")
async def login(body: Login, response: Response, db=Depends(get_db)):
    name = body.username.strip().lower()[:64]
    cutoff = time.monotonic() - 60
    for key in list(failures):
        failures[key] = [t for t in failures[key] if t > cutoff]
        if not failures[key]:
            del failures[key]
    if len(failures.get(name, [])) >= 10 or sum(map(len, failures.values())) >= 100:
        raise HTTPException(429, "too many attempts, wait a minute")
    claims = None
    if name == settings.admin_user.lower():
        if same(body.username, settings.admin_user) & same(body.password, settings.admin_password):
            claims = (ADMIN_ID, admin_version())
    elif settings.users_auth_url:
        try:
            async with httpx.AsyncClient(timeout=settings.users_auth_timeout_seconds) as client:
                vr = await client.post(
                    f"{settings.users_auth_url.rstrip('/')}/api/v1/auth/verify",
                    json={"username": name, "password": body.password, "system_code": "netcam"},
                )
            if vr.status_code == 200:
                vdata = vr.json()
                if vdata.get("valid"):
                    perms = set(vdata.get("permissions") or [])
                    if vdata.get("is_superuser") or "netcam:camera:write" in perms:
                        claims = (ADMIN_ID, admin_version())
                    elif "netcam:camera:read" in perms or "netcam:recording:read" in perms:
                        local_user = await db.scalar(select(User).where(User.username == name))
                        if not local_user:
                            local_user = User(
                                username=name[:32],
                                password_hash=hash_password(secrets.token_urlsafe(24)),
                                enabled=True,
                            )
                            db.add(local_user)
                            await db.commit()
                            await db.refresh(local_user)
                        if local_user.enabled:
                            claims = (local_user.id, str(local_user.token_version))
        except httpx.HTTPError as exc:
            log.warning("dev-users auth verify unavailable: %s", exc)

    if not claims and name != settings.admin_user.lower():
        user = await db.scalar(select(User).where(User.username == name))
        # Always hash, so response time does not reveal which usernames exist.
        ok = await asyncio.to_thread(verify_password, body.password,
                                     user.password_hash if user else DUMMY_HASH)
        if ok and user and user.enabled:
            claims = (user.id, str(user.token_version))
    if not claims:
        failures.setdefault(name, []).append(time.monotonic())
        raise HTTPException(401, "wrong username or password")
    response.set_cookie("session", make_session(settings.session_secret, *claims), httponly=True,
                        samesite="strict", secure=settings.cookie_secure, max_age=12 * 3600)
    return {"ok": True}


@app.post("/api/v1/logout")
async def logout(response: Response):
    response.delete_cookie("session")
    return {"ok": True}


@app.get("/api/health")
async def healthcheck():
    return {"ok": True}


# ---------- cameras ----------
class CameraIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    path: str
    notes: str = Field(default="", max_length=500)
    enabled: bool = True
    record_mode: str = settings.default_record_mode
    record_value: str = ""
    retention_days: int = Field(default=settings.default_retention_days, ge=1, le=3650)
    expected_kbps: int = Field(default=2000, ge=64, le=100000)

    @model_validator(mode="after")
    def check(self):
        if not PATH_RE.match(self.path):
            raise ValueError("path may only contain letters, digits, '_' and '-'")
        if not self.record_value:
            self.record_value = settings.default_duration if self.record_mode == "duration" else settings.default_size
        validate_limit(self.record_mode, self.record_value)
        return self


def urls(path: str) -> dict:
    h, user = settings.public_host, path
    on = settings.enable_stream_auth_webhook
    pw = "<PASSWORD>"
    return {
        "rtsp": f"rtsp://{user + ':' + pw + '@' if on else ''}{h}:{settings.rtsp_port}/{path}",
        "rtmp": f"rtmp://{h}:{settings.rtmp_port}/{path}" + (f"?user={user}&pass={pw}" if on else ""),
        "srt": f"srt://{h}:{settings.srt_port}?streamid=publish:{path}" + (f":{user}:{pw}" if on else ""),
    }


def view(cam: Camera) -> dict:
    state = {k: v for k, v in workers.live.get(cam.path, {}).items() if k not in ("t", "bytes", "source_id")}
    fields = ("id", "name", "path", "notes", "enabled", "record_mode", "record_value",
              "retention_days", "expected_kbps", "segment_seconds")
    return {**{f: getattr(cam, f) for f in fields}, "measured_kbps": round(cam.measured_kbps),
            "urls": urls(cam.path),
            "live": state or {"online": False, "kbps": 0, "readers": 0, "tracks": []}}


async def get_camera(camera_id: int, db) -> Camera:
    cam = await db.get(Camera, camera_id)
    if not cam:
        raise HTTPException(404, "camera not found")
    return cam


async def push(cam: Camera) -> str | None:
    try:
        await mediamtx.sync_path(cam)
    except httpx.HTTPError as exc:
        log.warning("sync failed: %s", exc)
        return "Saved, but MediaMTX could not be updated yet. It will be retried."
    return None


@router.get("/me")
async def me(who: Principal = Depends(current_user)):
    return {"username": who.username, "is_admin": who.is_admin}


class PasswordChange(BaseModel):
    current: str
    new: str = Field(min_length=10, max_length=128)


@router.post("/me/password", status_code=204)
async def change_password(body: PasswordChange, who: Principal = Depends(current_user), db=Depends(get_db)):
    if who.is_admin:
        raise HTTPException(400, "the admin password is set in .env")
    user = await db.get(User, who.id)
    if not await asyncio.to_thread(verify_password, body.current, user.password_hash):
        raise HTTPException(400, "current password is wrong")
    user.password_hash = await asyncio.to_thread(hash_password, body.new)
    user.token_version += 1
    await db.commit()


async def grants(db, who: Principal) -> dict[int, set[str]]:
    result: dict[int, set[str]] = {}
    for row in await db.execute(text(queries.USER_GRANTS), {"user_id": who.id}):
        result.setdefault(row.camera_id, set()).add(row.permission)
    return result


def limited_view(cam: Camera, permissions: set[str]) -> dict:
    """What a non-admin sees: no ingest URLs and no recording settings."""
    full = view(cam)
    status = full["live"] if "live.view" in permissions else {"online": False, "kbps": 0, "readers": 0, "tracks": []}
    return {**{k: full[k] for k in ("id", "name", "path", "notes", "enabled")},
            "live": status, "permissions": sorted(permissions)}


@router.get("/cameras")
async def cameras(who: Principal = Depends(current_user), db=Depends(get_db)):
    query = select(Camera).order_by(Camera.name)
    if who.is_admin:
        return [view(c) for c in await db.scalars(query)]
    mine = await grants(db, who)
    return [limited_view(c, mine[c.id]) for c in await db.scalars(query.where(Camera.id.in_(list(mine))))]


class CameraInfo(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    notes: str = Field(default="", max_length=500)


@router.patch("/cameras/{camera_id}/info", status_code=204)
async def update_info(camera_id: int, body: CameraInfo, who: Principal = Depends(current_user),
                      db=Depends(get_db)):
    await ensure(db, who, "camera.update_info", camera_id)
    cam = await get_camera(camera_id, db)
    cam.name, cam.notes = body.name, body.notes
    await db.commit()


@router.post("/cameras", status_code=201, dependencies=ADMIN)
async def create_camera(body: CameraIn, db=Depends(get_db)):
    password = secrets.token_urlsafe(18)
    cam = Camera(**body.model_dump(), password_hash=hash_password(password), measured_kbps=0,
                 segment_seconds=segment_seconds(body.record_mode, body.record_value, body.expected_kbps))
    db.add(cam)
    try:
        await db.commit()
    except IntegrityError:
        raise HTTPException(409, "that path is already used")
    return {**view(cam), "password": password, "warning": await push(cam)}


@router.put("/cameras/{camera_id}", dependencies=ADMIN)
async def update_camera(camera_id: int, body: CameraIn, db=Depends(get_db)):
    cam = await get_camera(camera_id, db)
    if body.path != cam.path:
        raise HTTPException(422, "path cannot be changed; create a new camera")
    for key, value in body.model_dump().items():
        setattr(cam, key, value)
    cam.segment_seconds = segment_seconds(cam.record_mode, cam.record_value,
                                          cam.measured_kbps or cam.expected_kbps)
    await db.commit()
    return {**view(cam), "warning": await push(cam)}


@router.post("/cameras/{camera_id}/rotate", dependencies=ADMIN)
async def rotate(camera_id: int, db=Depends(get_db)):
    cam = await get_camera(camera_id, db)
    password = secrets.token_urlsafe(18)
    cam.password_hash = hash_password(password)
    await db.commit()
    return {"password": password}


@router.delete("/cameras/{camera_id}", status_code=204, dependencies=ADMIN)
async def remove_camera(camera_id: int, db=Depends(get_db)):
    cam = await get_camera(camera_id, db)
    try:
        await mediamtx.delete_path(cam.path)
    except httpx.HTTPError:
        raise HTTPException(502, "MediaMTX is unreachable; camera not deleted")
    workers.live.pop(cam.path, None)
    await db.delete(cam)
    await db.commit()


# ---------- status, events, storage ----------
@router.get("/status")
async def status(who: Principal = Depends(current_user)):
    if not who.is_admin:
        return {"mediamtx_ok": workers.health["mediamtx_ok"]}
    method = workers.health["auth_method"]
    expected_http = settings.enable_stream_auth_webhook
    mismatch = method is not None and (method == "http") != expected_http
    return {**workers.health, "stream_auth": expected_http, "auth_mismatch": mismatch,
            "disk": workers.disk()}


@router.get("/events")
async def events(camera_id: int | None = None, limit: int = 50,
                 who: Principal = Depends(current_user), db=Depends(get_db)):
    query = select(Event, Camera.name).join(Camera, Camera.id == Event.camera_id)
    ids = await allowed(db, who, "event.view")
    if ids is not None:
        # Other event kinds can contain IP addresses or file names.
        query = query.where(Event.camera_id.in_(list(ids)), Event.kind.in_(("connect", "disconnect")))
    if camera_id:
        query = query.where(Event.camera_id == camera_id)
    rows = await db.execute(query.order_by(Event.at.desc()).limit(max(1, min(limit, 500))))
    return [{"id": e.id, "camera": n, "kind": e.kind, "detail": e.detail if who.is_admin else "",
             "at": e.at} for e, n in rows]


@router.get("/storage", dependencies=ADMIN)
async def storage(db=Depends(get_db)):
    rows = await db.execute(
        select(Camera.name, Camera.retention_days, func.count(Segment.id),
               func.coalesce(func.sum(Segment.size), 0), func.min(Segment.start_at),
               func.avg(Camera.measured_kbps), func.avg(Camera.expected_kbps))
        .outerjoin(Segment, Segment.camera_id == Camera.id).group_by(Camera.id))
    per, daily = [], 0.0
    for name, days, count, size, oldest, measured, expected in rows:
        per_day = float(measured or expected) * 1000 / 8 * 86400
        daily += per_day
        per.append({"name": name, "retention_days": days, "files": count, "bytes": int(size),
                    "oldest": oldest, "bytes_per_day": int(per_day)})
    disk = workers.disk()
    return {"disk": disk, "cameras": per, "bytes_per_day": int(daily),
            "days_until_full": round(disk["free"] / daily, 1) if daily else None,
            "retention_enabled": settings.retention_enabled,
            "emergency_delete_enabled": settings.emergency_delete_enabled,
            "last_cleanup": workers.health["last_cleanup"],
            "last_cleanup_result": workers.health["last_cleanup_result"]}


# ---------- recordings ----------
@router.get("/recordings")
async def recordings(camera_id: int | None = None, start: datetime | None = None,
                     end: datetime | None = None, offset: int = 0, limit: int = 50,
                     who: Principal = Depends(current_user), db=Depends(get_db)):
    where = []
    viewable = await allowed(db, who, "recording.view")
    downloadable = await allowed(db, who, "recording.download")
    if viewable is not None:
        where.append(Segment.camera_id.in_(list(viewable)))
    if camera_id:
        where.append(Segment.camera_id == camera_id)
    if start:
        where.append(Segment.end_at >= start)
    if end:
        where.append(Segment.start_at <= end)
    total = await db.scalar(select(func.count(Segment.id)).where(*where))
    rows = await db.execute(
        select(Segment, Camera.name).join(Camera).where(*where)
        .order_by(Segment.start_at.desc()).offset(max(offset, 0)).limit(max(1, min(limit, 200))))
    return {"total": total, "items": [
        {"id": s.id, "camera": n, "start": s.start_at, "end": s.end_at,
         "seconds": round((s.end_at - s.start_at).total_seconds()), "size": s.size,
         "complete": s.complete, "reason": s.reason,
         "can_download": downloadable is None or s.camera_id in downloadable} for s, n in rows]}


@router.get("/recordings/{segment_id}/file")
async def recording_file(segment_id: int, download: bool = False,
                         who: Principal = Depends(current_user), db=Depends(get_db)):
    seg = await db.get(Segment, segment_id)
    if not seg:
        raise HTTPException(404, "not found")
    await ensure(db, who, "recording.view", seg.camera_id)
    if download:
        await ensure(db, who, "recording.download", seg.camera_id)
    root = Path(settings.recordings_dir).resolve()
    target = (root / seg.filename).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise HTTPException(404, "file is no longer on disk")
    if download and not seg.complete:
        raise HTTPException(409, "still recording; download it after the segment closes")
    return FileResponse(target, media_type="video/mp4", filename=seg.filename.replace("/", "_"),
                        content_disposition_type="attachment" if download else "inline")


# ---------- live view (HLS proxied so the browser needs no MediaMTX access) ----------
@router.get("/live/{path}/{rest:path}")
async def live_proxy(path: str, rest: str, request: Request,
                     who: Principal = Depends(current_user), db=Depends(get_db)):
    # Strict file name: no slashes or "%", so a request cannot reach another camera's stream.
    if not PATH_RE.match(path) or not HLS_FILE_RE.match(rest):
        raise HTTPException(404)
    if not who.is_admin:
        camera_id = await db.scalar(select(Camera.id).where(Camera.path == path))
        await ensure(db, who, "live.view", camera_id or 0)
    try:
        r = await mediamtx.hls.get(f"/{path}/{rest}", params=dict(request.query_params))
    except httpx.HTTPError:
        raise HTTPException(502, "MediaMTX HLS is unreachable")
    return Response(r.content, status_code=r.status_code,
                    media_type=r.headers.get("content-type"), headers={"Cache-Control": "no-store"})


# ---------- MediaMTX auth webhook ----------
class AuthRequest(BaseModel):
    user: str = ""
    password: str = ""
    token: str = ""
    action: str
    path: str = ""
    protocol: str = ""
    ip: str = ""


@app.post("/api/v1/webhooks/mediamtx/auth")
async def mediamtx_auth(body: AuthRequest, secret: str = "", db=Depends(get_db)):
    if not same(secret, settings.webhook_secret):
        raise HTTPException(403, "bad webhook secret")
    # The backend's own account: control API, live proxy and playback.
    if same(body.user, settings.mediamtx_user) & same(body.password, settings.mediamtx_password):
        if body.action in ("api", "read", "playback"):
            return {}
    if not settings.enable_stream_auth_webhook:
        # MediaMTX points here but auth is switched off: allow streams, never the API.
        if body.action in ("publish", "read"):
            return {}
        raise HTTPException(401, "not allowed")
    credential = body.password or body.token
    if not credential:
        raise HTTPException(401, "credentials required")  # makes RTSP clients send them
    if body.action != "publish":
        raise HTTPException(401, "viewing is only allowed through the web console")
    cam = await db.scalar(select(Camera).where(Camera.path == body.path))
    ok = bool(cam and cam.enabled and (not body.user or body.user == cam.path)
              and await asyncio.to_thread(verify_password, credential, cam.password_hash))
    if not ok:
        if cam:
            db.add(Event(camera_id=cam.id, kind="auth_rejected", detail=f"{body.protocol} from {body.ip}"[:500]))
            await db.commit()
        raise HTTPException(401, "invalid credentials")
    return {}


app.include_router(router)
app.include_router(users.router)
