import asyncio
from datetime import UTC, datetime

from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.core.config import get_settings
from app.core.db import check_db_ready

router = APIRouter(tags=["operations"])


async def _check_mqtt_tcp(host: str, port: int, timeout: float = 1.5) -> bool:
    """Check whether the MQTT broker TCP port is reachable."""
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port),
            timeout=timeout,
        )
        writer.close()
        await writer.wait_closed()
        _ = reader
        return True
    except Exception:
        return False


@router.get("/health/live")
async def health_live() -> dict[str, str]:
    """Liveness probe."""
    return {
        "status": "ok",
        "timestamp": datetime.now(UTC).isoformat(),
    }


@router.get("/health/ready")
async def health_ready() -> JSONResponse:
    """Readiness probe verifying PostgreSQL and MQTT broker reachability."""
    settings = get_settings()
    db_ok, mqtt_ok = await asyncio.gather(
        check_db_ready(),
        _check_mqtt_tcp(settings.mqtt_host, settings.mqtt_port),
    )
    status_code = 200 if db_ok else 503
    return JSONResponse(
        status_code=status_code,
        content={
            "status": "ready" if db_ok else "not_ready",
            "checks": {
                "database": "ok" if db_ok else "error",
                "mqtt": "ok" if mqtt_ok else "unreachable",
            },
            "timestamp": datetime.now(UTC).isoformat(),
        },
    )


@router.get("/metrics")
async def prometheus_metrics() -> Response:
    """Expose Prometheus metrics."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
