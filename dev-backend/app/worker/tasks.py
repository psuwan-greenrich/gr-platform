import hashlib
import hmac
import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import bindparam, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events_bus import emit_live_event
from app.modules.alarms.models import Alarm, AlarmRule
from app.modules.assets.models import Device, DeviceStatus, MetricDefinition
from app.modules.control.models import Command
from app.modules.events.models import Event, EventOutbox, Webhook
from app.modules.telemetry.router import safe_column_name, safe_telemetry_table

log = logging.getLogger("gr.worker.tasks")

_OPERATORS = {
    "gt": lambda v, t: v > t,
    "gte": lambda v, t: v >= t,
    "lt": lambda v, t: v < t,
    "lte": lambda v, t: v <= t,
    "eq": lambda v, t: v == t,
}


async def process_command_ack(db: AsyncSession, payload: dict[str, Any]) -> bool:
    """Process an incoming MQTT command ack payload and update app.commands."""
    raw_id = payload.get("id") or payload.get("command_id")
    if not raw_id:
        return False
    try:
        cmd_id = UUID(str(raw_id))
    except ValueError:
        return False

    cmd = await db.get(Command, cmd_id)
    if cmd is None:
        return False

    status = str(payload.get("status", "")).lower()
    if status not in {"accepted", "succeeded", "failed"}:
        return False

    now = datetime.now(UTC)
    cmd.state = status
    cmd.ack_payload = payload
    if status in {"succeeded", "failed"}:
        cmd.completed_at = now
    if status == "failed":
        cmd.error_message = str(payload.get("error", ""))[:500]

    await emit_live_event(
        db,
        event_type="command.result",
        site_id=cmd.site_id,
        data={
            "command_id": str(cmd.id),
            "device_id": str(cmd.device_id),
            "state": cmd.state,
            "ack_payload": payload,
        },
    )
    await db.commit()
    return True


async def expire_timed_out_commands(db: AsyncSession) -> int:
    """Mark expired pending/sent/accepted commands as timed_out."""
    now = datetime.now(UTC)
    cmds = list(
        await db.scalars(
            select(Command).where(
                Command.state.in_(["pending", "sent", "accepted"]),
                Command.expires_at <= now,
            )
        )
    )
    for cmd in cmds:
        cmd.state = "timed_out"
        cmd.completed_at = now
        await emit_live_event(
            db,
            event_type="command.result",
            site_id=cmd.site_id,
            data={
                "command_id": str(cmd.id),
                "device_id": str(cmd.device_id),
                "state": "timed_out",
            },
        )
    if cmds:
        await db.commit()
    return len(cmds)


async def update_device_status_from_topic(
    db: AsyncSession, topic: str, seen_at: datetime | None = None
) -> None:
    """Update app.device_status when telemetry arrives for a known device topic."""
    device = await db.scalar(select(Device).where(Device.mqtt_topic == topic))
    if device is None:
        return
    now = seen_at or datetime.now(UTC)
    status_row = await db.get(DeviceStatus, device.id)
    if status_row is None:
        status_row = DeviceStatus(device_id=device.id, status="ONLINE", last_seen_at=now)
        db.add(status_row)
    else:
        status_row.status = "ONLINE"
        status_row.last_seen_at = now
        status_row.last_topic = topic
    await emit_live_event(
        db,
        event_type="device.status",
        site_id=device.site_id,
        data={"device_id": str(device.id), "status": status_row.status, "last_seen_at": now},
    )
    await db.commit()


async def evaluate_alarm_rules(db: AsyncSession) -> int:
    """Evaluate enabled alarm rules against latest mqtt_consumer telemetry."""
    rules = list(await db.scalars(select(AlarmRule).where(AlarmRule.is_enabled.is_(True))))
    if not rules:
        return 0

    devices = list(await db.scalars(select(Device).where(Device.is_enabled.is_(True))))
    if not devices:
        return 0

    mdefs = list(await db.scalars(select(MetricDefinition)))
    col_by_key = {m.key: safe_column_name(m.column_name) for m in mdefs}
    needed_cols = {
        col_by_key[r.metric_key] for r in rules if r.metric_key in col_by_key
    }
    if not needed_cols:
        return 0

    table = safe_telemetry_table()
    topics = [d.mqtt_topic for d in devices]
    col_sql = ", ".join(sorted(needed_cols | {"time", "topic"}))
    latest_by_topic: dict[str, dict[str, Any]] = {}
    try:
        sql = text(
            f"SELECT DISTINCT ON (topic) {col_sql} "
            f"FROM {table} WHERE topic IN :topics ORDER BY topic, time DESC"
        ).bindparams(bindparam("topics", expanding=True))
        res = await db.execute(sql, {"topics": topics})
        for row in res.mappings():
            latest_by_topic[str(row["topic"])] = dict(row)
    except Exception:
        return 0

    created_count = 0
    now = datetime.now(UTC)
    for rule in rules:
        op_fn = _OPERATORS.get(rule.operator)
        col = col_by_key.get(rule.metric_key)
        if op_fn is None or col is None:
            continue
        for dev in devices:
            if rule.site_id is not None and dev.site_id != rule.site_id:
                continue
            if rule.device_id is not None and dev.id != rule.device_id:
                continue
            telemetry_row = latest_by_topic.get(dev.mqtt_topic)
            if not telemetry_row or telemetry_row.get(col) is None:
                continue
            val = float(telemetry_row[col])
            if not op_fn(val, rule.threshold):
                continue

            # Cooldown check for active or recent alarm from this rule+device
            cooldown_since = now - timedelta(seconds=rule.cooldown_seconds)
            recent = await db.scalar(
                select(Alarm).where(
                    Alarm.rule_id == rule.id,
                    Alarm.device_id == dev.id,
                    Alarm.triggered_at >= cooldown_since,
                )
            )
            if recent is not None:
                continue

            alarm = Alarm(
                rule_id=rule.id,
                site_id=dev.site_id,
                device_id=dev.id,
                severity=rule.severity,
                status="active",
                metric_key=rule.metric_key,
                metric_value=val,
                threshold=rule.threshold,
                message=(
                    f"{rule.name}: {rule.metric_key}={val} "
                    f"(threshold {rule.operator} {rule.threshold})"
                ),
                triggered_at=now,
            )
            db.add(alarm)
            await db.flush()
            await emit_live_event(
                db,
                event_type="alarm.triggered",
                site_id=dev.site_id,
                data={
                    "alarm_id": str(alarm.id),
                    "device_id": str(dev.id),
                    "severity": alarm.severity,
                    "message": alarm.message,
                },
            )
            created_count += 1

    if created_count:
        await db.commit()
    return created_count


def sign_webhook_payload(secret: str, raw_body: bytes) -> str:
    """Compute HMAC-SHA256 signature header value for outgoing webhooks."""
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


async def deliver_event_outbox(
    db: AsyncSession,
    *,
    http_client: httpx.AsyncClient | None = None,
    max_attempts: int = 5,
) -> int:
    """Deliver pending outbox events as signed webhooks with safe retries."""
    now = datetime.now(UTC)
    entries = list(
        await db.scalars(
            select(EventOutbox)
            .where(
                EventOutbox.status == "pending",
                EventOutbox.next_attempt_at <= now,
            )
            .limit(50)
        )
    )
    if not entries:
        return 0

    delivered = 0
    owns_client = http_client is None
    client = http_client or httpx.AsyncClient(timeout=5.0)
    try:
        for entry in entries:
            event = await db.get(Event, entry.event_id)
            webhook = await db.get(Webhook, entry.webhook_id)
            if event is None or webhook is None or not webhook.is_enabled:
                entry.status = "failed"
                entry.last_error = "Webhook disabled or missing"
                continue

            body_bytes = json.dumps(
                {
                    "id": event.id,
                    "type": event.type,
                    "version": event.version,
                    "source": event.source,
                    "site_id": str(event.site_id) if event.site_id else None,
                    "time": event.time.isoformat(),
                    "data": event.data,
                },
                separators=(",", ":"),
            ).encode("utf-8")
            sig = sign_webhook_payload(webhook.secret, body_bytes)
            headers = {
                "Content-Type": "application/json",
                "X-GreenRich-Signature": sig,
                "X-GreenRich-Event-Id": event.id,
            }
            entry.attempts += 1
            try:
                resp = await client.post(webhook.url, content=body_bytes, headers=headers)
                resp.raise_for_status()
                entry.status = "delivered"
                entry.delivered_at = datetime.now(UTC)
                delivered += 1
            except Exception as exc:
                entry.last_error = str(exc)[:500]
                if entry.attempts >= max_attempts:
                    entry.status = "failed"
                else:
                    backoff = min(300, 5 * (2 ** (entry.attempts - 1)))
                    entry.next_attempt_at = datetime.now(UTC) + timedelta(seconds=backoff)
        await db.commit()
    finally:
        if owns_client:
            await client.aclose()
    return delivered
