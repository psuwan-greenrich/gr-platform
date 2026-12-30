"""Send camera offline and recovery alerts to dev-notify."""
import logging
from datetime import datetime, timezone
from uuid import uuid4

import httpx

from .config import settings

log = logging.getLogger("surv")

_client: httpx.AsyncClient | None = None


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=settings.notify_timeout_seconds)
    return _client


def build_camera_alert_payload(
    *,
    camera_id: int,
    camera_name: str,
    camera_path: str,
    offline: bool,
    stream_source: str = "",
) -> dict:
    """Build an IncomingAlert payload compatible with dev-notify /api/v1/alerts."""
    if offline:
        event_type = "camera.lost"
        severity = "warning"
        detail = f" (last source: {stream_source})" if stream_source else ""
        message = f"Camera '{camera_name}' ({camera_path}) went offline{detail}"
    else:
        event_type = "camera.recovered"
        severity = "info"
        message = f"Camera '{camera_name}' ({camera_path}) is back online"

    return {
        "schema_version": "1.0",
        "event_id": f"cam4g-{'lost' if offline else 'rec'}-{camera_path}-{uuid4().hex[:12]}",
        "source": "dev-cam4g",
        "category": "camera",
        "event_type": event_type,
        "severity": severity,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "device_id": camera_path,
        "message": message,
        "metadata": {
            "camera_id": camera_id,
            "camera_name": camera_name,
            "camera_path": camera_path,
            "stream_source": stream_source,
            "rtsp_url": f"rtsp://{settings.public_host}:{settings.rtsp_port}/{camera_path}",
        },
    }


async def send_camera_event(
    *,
    camera_id: int,
    camera_name: str,
    camera_path: str,
    offline: bool,
    stream_source: str = "",
    client: httpx.AsyncClient | None = None,
) -> bool:
    """Dispatch a camera offline/recovery notification. Returns True if sent, False otherwise."""
    if not settings.notify_enabled or not settings.notify_url.strip():
        return False
    if not offline and not settings.notify_send_recovery:
        return False

    payload = build_camera_alert_payload(
        camera_id=camera_id,
        camera_name=camera_name,
        camera_path=camera_path,
        offline=offline,
        stream_source=stream_source,
    )
    headers = {"Content-Type": "application/json"}
    if settings.notify_api_key:
        headers["X-API-Key"] = settings.notify_api_key

    url = f"{settings.notify_url.rstrip('/')}/api/v1/alerts"
    http = client or _get_client()
    try:
        resp = await http.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        return True
    except Exception as exc:
        log.warning("notify %s (%s) failed: %s", camera_path, payload["event_type"], exc)
        return False
