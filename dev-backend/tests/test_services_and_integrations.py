from typing import Any
from uuid import uuid4

import httpx
from httpx import AsyncClient
from sqlalchemy import select

from app.core.db import get_session_factory
from app.core.security import create_access_token, hash_password
from app.integrations.netcam.client import NetcamClient
from app.integrations.notify.client import NotifyClient
from app.integrations.upimage.client import UpimageClient
from app.main import app as fastapi_app
from app.modules.auth.models import Role, User
from app.modules.cameras.router import get_netcam_client, get_upimage_client


async def _make_admin_token() -> str:
    suffix = uuid4().hex[:8]
    factory = get_session_factory()
    async with factory() as db:
        role = await db.scalar(select(Role).where(Role.name == "admin"))
        assert role is not None
        user = User(
            username=f"svcadmin_{suffix}",
            email=f"svcadmin_{suffix}@greenrich.test",
            password_hash=hash_password("TestPassword!123"),
            is_active=True,
            is_superuser=True,
            roles=[role],
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return create_access_token(
            subject=str(user.id),
            username=user.username,
            roles=[role.name],
            permissions=[p.code for p in role.permissions],
            site_ids=None,
            is_superuser=True,
        )


async def test_services_registry_and_integrations(client: AsyncClient) -> None:
    token = await _make_admin_token()
    headers = {"Authorization": f"Bearer {token}"}

    # Seeded services present
    list_resp = await client.get("/api/v1/services", headers=headers)
    assert list_resp.status_code == 200
    names = {s["name"] for s in list_resp.json()}
    assert {"netcam", "notify", "upimage"}.issubset(names)

    # Register a new future service
    suffix = uuid4().hex[:6]
    create_resp = await client.post(
        "/api/v1/services",
        headers=headers,
        json={
            "name": f"weather_{suffix}",
            "display_name": "Weather Station",
            "base_url": "http://dev-weather:8000",
            "health_path": "/health",
            "adapter": "app.integrations.weather",
            "permissions": ["weather:forecast:read"],
        },
    )
    assert create_resp.status_code == 201

    # Mock netcam + upimage transports
    def _netcam_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/login":
            return httpx.Response(200, json={"ok": True})
        if request.url.path == "/api/v1/cameras":
            return httpx.Response(
                200,
                json=[{"id": 1, "name": "Gate Cam", "path": "cam-01", "enabled": True}],
            )
        if request.url.path == "/api/v1/recordings":
            return httpx.Response(
                200,
                json={"total": 1, "items": [{"id": 10, "camera": "Gate Cam", "size": 1024}]},
            )
        return httpx.Response(404)

    def _upimage_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/images":
            return httpx.Response(200, json={"images": ["snap_001.jpg"]})
        return httpx.Response(404)

    # Override dependencies on the app mounted by client
    # Note: conftest creates a fresh app per fixture, so we patch the module factories directly.
    import app.modules.cameras.router as cam_router

    orig_netcam = cam_router.get_netcam_client
    orig_upimage = cam_router.get_upimage_client
    _ = fastapi_app

    # Use dependency_overrides via ASGITransport's app
    transport_app: Any = client._transport.app  # type: ignore[attr-defined]
    transport_app.dependency_overrides[get_netcam_client] = lambda: NetcamClient(
        transport=httpx.MockTransport(_netcam_handler)
    )
    transport_app.dependency_overrides[get_upimage_client] = lambda: UpimageClient(
        transport=httpx.MockTransport(_upimage_handler)
    )
    try:
        cams = await client.get("/api/v1/cameras", headers=headers)
        assert cams.status_code == 200
        assert cams.json()[0]["path"] == "cam-01"

        recs = await client.get("/api/v1/recordings", headers=headers)
        assert recs.status_code == 200
        assert recs.json()["total"] == 1

        snaps = await client.get("/api/v1/snapshots", headers=headers)
        assert snaps.status_code == 200
        assert snaps.json()["items"][0]["filename"] == "snap_001.jpg"

        pb = await client.post(
            "/api/v1/cameras/1/playback-token",
            headers=headers,
            json={"ttl_seconds": 120},
        )
        assert pb.status_code == 200
        pb_data = pb.json()
        assert pb_data["path"] == "cam-01"
        assert "hls" in pb_data["urls"]

        # Simulate netcam outage -> 503 RFC 9457, while snapshots still work
        def _broken_netcam(_request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("connection refused")

        transport_app.dependency_overrides[get_netcam_client] = lambda: NetcamClient(
            transport=httpx.MockTransport(_broken_netcam)
        )
        down_resp = await client.get("/api/v1/cameras", headers=headers)
        assert down_resp.status_code == 503
        assert down_resp.headers["content-type"].startswith("application/problem+json")

        still_ok = await client.get("/api/v1/snapshots", headers=headers)
        assert still_ok.status_code == 200
    finally:
        transport_app.dependency_overrides.clear()
        cam_router.get_netcam_client = orig_netcam
        cam_router.get_upimage_client = orig_upimage

    # NotifyClient unit check
    def _notify_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-api-key"] == "dev-notify-secret-key"
        return httpx.Response(202, json={"accepted": True, "event_id": "e1"})

    notify = NotifyClient(transport=httpx.MockTransport(_notify_handler))
    res = await notify.send_alert({"event_id": "e1"})
    assert res["accepted"] is True
