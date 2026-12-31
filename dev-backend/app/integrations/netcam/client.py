from typing import Any

import httpx

from app.core.config import get_settings
from app.integrations.http import IntegrationError, request_with_retry


class NetcamClient:
    """Async adapter for dev-netcam (surv-backend:8000) using cookie-based session auth."""

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        settings = get_settings()
        self.base_url = settings.netcam_url.rstrip("/")
        self.username = settings.netcam_username
        self.password = settings.netcam_password
        self._transport = transport

    def _new_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self.base_url,
            timeout=5.0,
            transport=self._transport,
        )

    async def _login(self, client: httpx.AsyncClient) -> None:
        resp = await request_with_retry(
            client,
            "POST",
            "/api/v1/login",
            service="netcam",
            json={"username": self.username, "password": self.password},
        )
        if resp.status_code != 200:
            raise IntegrationError("netcam", f"netcam login failed ({resp.status_code})", 502)

    async def list_cameras(self) -> list[dict[str, Any]]:
        async with self._new_client() as client:
            await self._login(client)
            resp = await request_with_retry(client, "GET", "/api/v1/cameras", service="netcam")
            if resp.status_code != 200:
                raise IntegrationError("netcam", f"netcam cameras error ({resp.status_code})", 502)
            data = resp.json()
            return list(data) if isinstance(data, list) else []

    async def list_recordings(
        self,
        *,
        camera_id: int | None = None,
        start: str | None = None,
        end: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"offset": offset, "limit": limit}
        if camera_id is not None:
            params["camera_id"] = camera_id
        if start:
            params["start"] = start
        if end:
            params["end"] = end

        async with self._new_client() as client:
            await self._login(client)
            resp = await request_with_retry(
                client,
                "GET",
                "/api/v1/recordings",
                service="netcam",
                params=params,
            )
            if resp.status_code != 200:
                raise IntegrationError(
                    "netcam", f"netcam recordings error ({resp.status_code})", 502
                )
            data: dict[str, Any] = resp.json()
            return data
