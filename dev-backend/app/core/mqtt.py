import json
from typing import Any

import aiomqtt

from app.core.config import get_settings


async def publish_mqtt_message(
    topic: str,
    payload: dict[str, Any],
    *,
    qos: int = 1,
    retain: bool = False,
) -> None:
    """Publish a JSON payload to Mosquitto MQTT."""
    settings = get_settings()
    async with aiomqtt.Client(
        hostname=settings.mqtt_host,
        port=settings.mqtt_port,
        username=settings.mqtt_username or None,
        password=settings.mqtt_password or None,
        timeout=5.0,
    ) as client:
        await client.publish(
            topic,
            payload=json.dumps(payload).encode("utf-8"),
            qos=qos,
            retain=retain,
        )
