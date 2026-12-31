from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from cryptography.hazmat.primitives import serialization

from app.core.config import get_settings


def create_playback_token(
    *,
    camera_id: str,
    camera_path: str,
    actor_id: str,
    ttl_seconds: int = 300,
) -> tuple[str, datetime, dict[str, str]]:
    """Mint a short-lived signed playback JWT and MediaMTX stream URLs."""
    settings = get_settings()
    now = datetime.now(UTC)
    exp = now + timedelta(seconds=ttl_seconds)

    payload: dict[str, Any] = {
        "sub": actor_id,
        "scope": "mediamtx:playback",
        "camera_id": camera_id,
        "path": camera_path,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    pem = settings.jwt_private_key_pem.replace("\\n", "\n").strip().encode("utf-8")
    private_key = serialization.load_pem_private_key(pem, password=None)
    token = jwt.encode(
        payload,
        private_key,  # type: ignore[arg-type]
        algorithm=settings.jwt_algorithm,
        headers={"kid": settings.jwt_key_id},
    )

    hls_base = settings.mediamtx_hls_url.rstrip("/")
    webrtc_base = settings.mediamtx_webrtc_url.rstrip("/")
    rtsp_base = settings.mediamtx_rtsp_url.rstrip("/")
    urls = {
        "hls": f"{hls_base}/{camera_path}/index.m3u8?token={token}",
        "webrtc": f"{webrtc_base}/{camera_path}/whep?token={token}",
        "rtsp": f"{rtsp_base}/{camera_path}?token={token}",
    }
    return token, exp, urls
