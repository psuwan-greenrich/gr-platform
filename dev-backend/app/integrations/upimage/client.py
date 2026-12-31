from typing import Any

import httpx

from app.core.config import get_settings
from app.integrations.http import IntegrationError, request_with_retry


class UpimageClient:
    """Async adapter for dev-upimage (cam-ftp-viewer:8000)."""

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        settings = get_settings()
        self.base_url = settings.upimage_url.rstrip("/")
        self._transport = transport

    async def list_snapshots(self, limit: int = 50) -> list[dict[str, Any]]:
        async with httpx.AsyncClient(
            base_url=self.base_url, timeout=5.0, transport=self._transport
        ) as client:
            resp = await request_with_retry(
                client,
                "GET",
                "/api/images",
                service="upimage",
            )
            if resp.status_code != 200:
                raise IntegrationError("upimage", f"upimage error ({resp.status_code})", 502)
            raw = resp.json()
            names = list(raw.get("images", []))[:limit]
            return [
                {
                    "filename": name,
                    "image_path": f"/images/{name}",
                    "image_url": f"{self.base_url}/images/{name}",
                }
                for name in names
            ]
