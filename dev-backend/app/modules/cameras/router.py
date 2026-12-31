from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.integrations.mediamtx.client import create_playback_token
from app.integrations.netcam.client import NetcamClient
from app.integrations.upimage.client import UpimageClient
from app.modules.auth.audit import record_audit_log
from app.modules.auth.deps import Principal, require_permission

router = APIRouter(tags=["cameras"])


def get_netcam_client() -> NetcamClient:
    return NetcamClient()


def get_upimage_client() -> UpimageClient:
    return UpimageClient()


class PlaybackTokenRequest(BaseModel):
    path: str | None = Field(default=None, min_length=1, max_length=64)
    ttl_seconds: int = Field(default=300, ge=30, le=3600)


class PlaybackTokenResponse(BaseModel):
    camera_id: str
    path: str
    token: str
    expires_at: datetime
    urls: dict[str, str]


@router.get("/cameras")
async def list_cameras(
    request: Request,
    principal: Principal = Depends(require_permission("netcam:camera:read")),
    netcam: NetcamClient = Depends(get_netcam_client),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    """List cameras from dev-netcam and audit camera access."""
    cameras = await netcam.list_cameras()
    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="camera.list",
        resource_type="camera",
        request=request,
        details={"count": len(cameras)},
    )
    await db.commit()
    return cameras


@router.get("/recordings")
async def list_recordings(
    request: Request,
    camera_id: int | None = None,
    start: str | None = None,
    end: str | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    principal: Principal = Depends(require_permission("netcam:recording:read")),
    netcam: NetcamClient = Depends(get_netcam_client),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """List recordings from dev-netcam."""
    result = await netcam.list_recordings(
        camera_id=camera_id,
        start=start,
        end=end,
        offset=offset,
        limit=limit,
    )
    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="camera.recordings_listed",
        resource_type="recording",
        resource_id=str(camera_id or "all"),
        request=request,
    )
    await db.commit()
    return result


@router.get("/snapshots")
async def list_snapshots(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    principal: Principal = Depends(require_permission("upimage:snapshot:read")),
    upimage: UpimageClient = Depends(get_upimage_client),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """List intrusion snapshots from dev-upimage."""
    items = await upimage.list_snapshots(limit=limit)
    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="camera.snapshots_listed",
        resource_type="snapshot",
        request=request,
        details={"count": len(items)},
    )
    await db.commit()
    return {"items": items, "count": len(items)}


@router.post("/cameras/{camera_id}/playback-token", response_model=PlaybackTokenResponse)
async def issue_playback_token(
    camera_id: str,
    request: Request,
    body: PlaybackTokenRequest | None = None,
    principal: Principal = Depends(require_permission("netcam:camera:read")),
    netcam: NetcamClient = Depends(get_netcam_client),
    db: AsyncSession = Depends(get_db),
) -> PlaybackTokenResponse:
    """Issue a short-lived MediaMTX playback token and stream URLs."""
    ttl = body.ttl_seconds if body else 300
    cam_path = body.path if body and body.path else None

    if not cam_path:
        cameras = await netcam.list_cameras()
        match = next((c for c in cameras if str(c.get("id")) == str(camera_id)), None)
        if match is None:
            raise HTTPException(status_code=404, detail="Camera not found")
        cam_path = str(match["path"])

    token, exp, urls = create_playback_token(
        camera_id=str(camera_id),
        camera_path=cam_path,
        actor_id=principal.actor_id,
        ttl_seconds=ttl,
    )
    await record_audit_log(
        db,
        actor_type=principal.actor_type,
        actor_id=principal.actor_id,
        action="camera.playback_token_issued",
        resource_type="camera",
        resource_id=str(camera_id),
        request=request,
        details={"path": cam_path, "ttl_seconds": ttl},
    )
    await db.commit()
    return PlaybackTokenResponse(
        camera_id=str(camera_id),
        path=cam_path,
        token=token,
        expires_at=exp,
        urls=urls,
    )
