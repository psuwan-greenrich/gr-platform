"""Background loops: status polling, config reconcile, file indexing, retention."""
import asyncio
import logging
import os
import shutil
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select

from . import mediamtx, notify
from .config import settings
from .db import Session
from .logic import end_reason, needs_update, parse_segment_name, path_state, segment_seconds
from .models import Camera, Event, Segment, now

log = logging.getLogger("surv")
SETTLE_SECONDS = 60

# In-memory live state. Rebuilt from MediaMTX after a restart.
live: dict[str, dict] = {}
health = {"mediamtx_ok": False, "mediamtx_error": "", "auth_method": None,
          "last_scan": None, "last_cleanup": None, "last_cleanup_result": "never run"}


async def poll_once() -> None:
    try:
        items = await mediamtx.list_paths()
        health["auth_method"] = await mediamtx.auth_method()
    except Exception as exc:
        # Unknown is not the same as offline: do not log false disconnects.
        health.update(mediamtx_ok=False, mediamtx_error=str(exc)[:300])
        return
    health.update(mediamtx_ok=True, mediamtx_error="")
    states = {i["name"]: path_state(i) for i in items}
    t = time.monotonic()
    pending_notifications: list[tuple[bool, int, str, str, str]] = []
    async with Session() as db:
        for cam in (await db.scalars(select(Camera))).all():
            new = states.get(cam.path) or path_state({})
            old = live.get(cam.path)
            kbps = 0.0
            if old and old["online"] and new["online"] and new["source_id"] == old["source_id"]:
                kbps = max(new["bytes"] - old["bytes"], 0) * 8 / 1000 / max(t - old["t"], 0.001)
                if kbps > 0:
                    cam.measured_kbps = kbps if not cam.measured_kbps else cam.measured_kbps * 0.95 + kbps * 0.05
            if old is not None:
                reconnected = old["online"] and new["online"] and old["source_id"] != new["source_id"]
                went_offline = old["online"] and not new["online"]
                came_online = new["online"] and not old["online"]
                if reconnected or went_offline:
                    db.add(Event(camera_id=cam.id, kind="disconnect", detail=old["source"] or ""))
                if reconnected or came_online:
                    db.add(Event(camera_id=cam.id, kind="connect", detail=new["source"] or ""))
                if went_offline:
                    pending_notifications.append((True, cam.id, cam.name, cam.path, old["source"] or ""))
                elif came_online:
                    pending_notifications.append((False, cam.id, cam.name, cam.path, new["source"] or ""))
            live[cam.path] = {**new, "kbps": round(kbps, 1), "t": t}
        await db.commit()
    for offline, cam_id, cam_name, cam_path, stream_source in pending_notifications:
        await notify.send_camera_event(
            camera_id=cam_id,
            camera_name=cam_name,
            camera_path=cam_path,
            offline=offline,
            stream_source=stream_source,
        )


async def reconcile_once() -> None:
    async with Session() as db:
        for cam in (await db.scalars(select(Camera))).all():
            if cam.record_mode == "size" and cam.measured_kbps:
                online = live.get(cam.path, {}).get("online", False)
                wanted = segment_seconds("size", cam.record_value, cam.measured_kbps)
                if (settings.size_apply_while_online or not online) and needs_update(cam.segment_seconds, wanted):
                    db.add(Event(camera_id=cam.id, kind="segment_adjusted",
                                 detail=f"{cam.segment_seconds}s -> {wanted}s"))
                    cam.segment_seconds = wanted
                    await db.commit()
            try:
                await mediamtx.sync_path(cam)
            except Exception as exc:
                log.warning("sync %s failed: %s", cam.path, exc)


def list_files(camera_path: str) -> list[tuple[str, int, float]]:
    folder = Path(settings.recordings_dir) / camera_path
    if not folder.is_dir() or folder.is_symlink():
        return []
    result = []
    for entry in os.scandir(folder):
        if entry.is_file(follow_symlinks=False) and entry.name.endswith(".mp4"):
            stat = entry.stat()
            result.append((entry.name, stat.st_size, stat.st_mtime))
    return sorted(result)


async def scan_once() -> None:
    tz = ZoneInfo(settings.recordings_tz)
    async with Session() as db:
        for cam in (await db.scalars(select(Camera))).all():
            files = await asyncio.to_thread(list_files, cam.path)
            rows = {s.filename: s for s in await db.scalars(select(Segment).where(Segment.camera_id == cam.id))}
            drops = list(await db.scalars(select(Event.at).where(
                Event.camera_id == cam.id, Event.kind == "disconnect")))
            online = live.get(cam.path, {}).get("online", False)
            seen = set()
            for index, (name, size, mtime) in enumerate(files):
                start = parse_segment_name(name, tz)
                if start is None:
                    continue
                rel = f"{cam.path}/{name}"
                seen.add(rel)
                end = max(datetime.fromtimestamp(mtime, timezone.utc), start)
                newest = index == len(files) - 1
                # With MediaMTX unreachable the newest file may still be open.
                unsure = newest and (online or not health["mediamtx_ok"])
                complete = not unsure and (not newest or time.time() - mtime > SETTLE_SECONDS)
                row = rows.get(rel)
                if row is None:
                    row = Segment(camera_id=cam.id, filename=rel, start_at=start,
                                  end_at=end, size=size, complete=False, reason="")
                    db.add(row)
                row.end_at, row.size = end, size
                if complete and not row.complete:
                    row.reason = end_reason(start, end, cam.record_mode, cam.segment_seconds, drops)
                row.complete = complete
            # Drop rows whose file is gone, but never because the whole mount is missing.
            if os.path.isdir(os.path.join(settings.recordings_dir, cam.path)):
                for rel, row in rows.items():
                    if rel not in seen:
                        await db.delete(row)
        await db.commit()
    health["last_scan"] = now().isoformat()


def disk() -> dict:
    try:
        u = shutil.disk_usage(settings.recordings_dir)
    except OSError as exc:
        return {"error": str(exc), "percent": 0, "total": 0, "used": 0, "free": 0, "level": "critical"}
    percent = round((u.total - u.free) / u.total * 100, 1)
    level = ("critical" if percent >= settings.disk_critical_percent
             else "warning" if percent >= settings.disk_warn_percent else "ok")
    return {"total": u.total, "used": u.total - u.free, "free": u.free, "percent": percent, "level": level}


async def _remove(db, seg: Segment, why: str) -> bool:
    root = Path(settings.recordings_dir).resolve()
    target = (root / seg.filename).resolve()
    if not target.is_relative_to(root):
        return False
    try:
        target.unlink(missing_ok=True)
    except OSError as exc:
        log.error("cannot delete %s: %s", seg.filename, exc)
        return False
    db.add(Event(camera_id=seg.camera_id, kind="deleted", detail=f"{why}: {seg.filename}"))
    await db.delete(seg)
    return True


async def cleanup_once() -> None:
    await scan_once()
    removed = 0
    async with Session() as db:
        await db.execute(delete(Event).where(Event.at < now() - timedelta(days=90)))
        if settings.retention_enabled:
            for cam in (await db.scalars(select(Camera))).all():
                cutoff = now() - timedelta(days=cam.retention_days)
                old = await db.scalars(select(Segment).where(
                    Segment.camera_id == cam.id, Segment.complete, Segment.end_at < cutoff))
                for seg in old.all():
                    removed += await _remove(db, seg, "retention")
        if settings.emergency_delete_enabled and "error" not in disk() and disk()["level"] == "critical":
            floor = now() - timedelta(hours=settings.min_keep_hours)
            oldest = await db.scalars(select(Segment).where(
                Segment.complete, Segment.end_at < floor).order_by(Segment.start_at).limit(200))
            for seg in oldest.all():
                if disk()["level"] != "critical":
                    break
                removed += await _remove(db, seg, "disk_critical")
        await db.commit()
    enabled = settings.retention_enabled or settings.emergency_delete_enabled
    health["last_cleanup"] = now().isoformat()
    health["last_cleanup_result"] = f"removed {removed} file(s)" if enabled else "deletion disabled"


async def _loop(job, seconds: int) -> None:
    while True:
        try:
            await job()
        except Exception:
            log.exception("%s failed", job.__name__)
        await asyncio.sleep(seconds)


def start() -> list[asyncio.Task]:
    jobs = [(poll_once, settings.poll_seconds), (reconcile_once, 30),
            (scan_once, settings.scan_seconds), (cleanup_once, 600)]
    # scan and cleanup share a lock so they never insert the same row twice
    lock = asyncio.Lock()

    def guarded(job):
        async def run():
            async with lock:
                await job()
        run.__name__ = job.__name__
        return run

    return [asyncio.create_task(_loop(guarded(j) if j in (scan_once, cleanup_once) else j, s))
            for j, s in jobs]
