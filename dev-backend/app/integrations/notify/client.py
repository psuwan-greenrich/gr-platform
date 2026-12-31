from typing import Any

import httpx

from app.core.config import get_settings
from app.integrations.http import IntegrationError, request_with_retry


class NotifyClient:
    """Async adapter for dev-notify (dev-notify:4200)."""

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        settings = get_settings()
        self.base_url = settings.notify_url.rstrip("/")
        self.api_key = settings.notify_api_key
        self._transport = transport

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["X-API-Key"] = self.api_key
        return headers

    async def send_alert(self, payload: dict[str, Any]) -> dict[str, Any]:
        async with httpx.AsyncClient(
            base_url=self.base_url, timeout=5.0, transport=self._transport
        ) as client:
            resp = await request_with_retry(
                client,
                "POST",
                "/api/v1/alerts",
                service="notify",
                json=payload,
                headers=self._headers(),
            )
            if resp.status_code not in (200, 202):
                raise IntegrationError("notify", f"notify error ({resp.status_code})", 502)
            data: dict[str, Any] = resp.json()
            return data

    async def list_channels(self) -> dict[str, Any]:
        async with httpx.AsyncClient(
            base_url=self.base_url, timeout=5.0, transport=self._transport
        ) as client:
            resp = await request_with_retry(
                client,
                "GET",
                "/api/v1/channels",
                service="notify",
                headers=self._headers(),
            )
            if resp.status_code != 200:
                raise IntegrationError("notify", f"notify channels error ({resp.status_code})", 502)
            data: dict[str, Any] = resp.json()
            return data
