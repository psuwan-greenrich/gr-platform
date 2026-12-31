import asyncio
from typing import Any

import httpx


class IntegrationError(Exception):
    """Raised when an upstream service is unreachable or returns an unexpected error."""

    def __init__(self, service: str, detail: str, status_code: int = 503) -> None:
        super().__init__(detail)
        self.service = service
        self.detail = detail
        self.status_code = status_code


async def request_with_retry(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    *,
    service: str,
    max_attempts: int = 2,
    **kwargs: Any,
) -> httpx.Response:
    """Execute an HTTP request with bounded timeout and safe retries on transient errors."""
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            resp = await client.request(method, url, **kwargs)
            if resp.status_code >= 500 and attempt < max_attempts:
                await asyncio.sleep(0.2 * attempt)
                continue
            return resp
        except httpx.HTTPError as exc:
            last_exc = exc
            if attempt < max_attempts:
                await asyncio.sleep(0.2 * attempt)
    raise IntegrationError(service, f"{service} unavailable: {last_exc}")
