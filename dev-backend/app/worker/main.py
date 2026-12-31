import asyncio
import contextlib
import json
import logging
import signal

import aiomqtt

from app.core.config import get_settings
from app.core.db import dispose_engine, get_session_factory
from app.core.logging import configure_logging
from app.worker.tasks import (
    deliver_event_outbox,
    evaluate_alarm_rules,
    expire_timed_out_commands,
    process_command_ack,
    update_device_status_from_topic,
)

log = logging.getLogger("gr.worker")


async def _mqtt_loop(stop_event: asyncio.Event) -> None:
    settings = get_settings()
    factory = get_session_factory()
    while not stop_event.is_set():
        try:
            async with aiomqtt.Client(
                hostname=settings.mqtt_host,
                port=settings.mqtt_port,
                username=settings.mqtt_username or None,
                password=settings.mqtt_password or None,
            ) as client:
                await client.subscribe("iiot/+/+/cmd/ack", qos=1)
                await client.subscribe("+/+", qos=0)
                log.info(
                    "Worker subscribed to MQTT broker %s:%s",
                    settings.mqtt_host,
                    settings.mqtt_port,
                )
                async for message in client.messages:
                    if stop_event.is_set():
                        break
                    topic = str(message.topic)
                    async with factory() as db:
                        if topic.endswith("/cmd/ack"):
                            try:
                                raw = message.payload
                                if isinstance(raw, (bytes, bytearray)):
                                    payload = json.loads(raw.decode("utf-8"))
                                    if isinstance(payload, dict):
                                        await process_command_ack(db, payload)
                            except Exception as exc:
                                log.warning("Failed to process cmd/ack on %s: %s", topic, exc)
                        else:
                            await update_device_status_from_topic(db, topic)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.warning("MQTT listener error (%s); reconnecting in 5s", exc)
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop_event.wait(), timeout=5.0)


async def _periodic_loop(stop_event: asyncio.Event) -> None:
    factory = get_session_factory()
    while not stop_event.is_set():
        try:
            async with factory() as db:
                await expire_timed_out_commands(db)
                await evaluate_alarm_rules(db)
                await deliver_event_outbox(db)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.warning("Worker periodic loop error: %s", exc)
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop_event.wait(), timeout=5.0)


async def run_worker() -> None:
    """Run MQTT listener and periodic worker tasks until stopped."""
    settings = get_settings()
    configure_logging(settings.log_level)
    stop_event = asyncio.Event()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(NotImplementedError):
            loop.add_signal_handler(sig, stop_event.set)

    log.info("GreenRich worker started (env=%s)", settings.app_env)
    mqtt_task = asyncio.create_task(_mqtt_loop(stop_event))
    periodic_task = asyncio.create_task(_periodic_loop(stop_event))
    try:
        await stop_event.wait()
    finally:
        for task in (mqtt_task, periodic_task):
            task.cancel()
        await asyncio.gather(mqtt_task, periodic_task, return_exceptions=True)
        await dispose_engine()
        log.info("GreenRich worker stopped")


def main() -> None:
    """Entrypoint for `python -m app.worker.main`."""
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(run_worker())


if __name__ == "__main__":
    main()
