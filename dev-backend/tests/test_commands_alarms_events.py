from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import httpx
from httpx import AsyncClient
from sqlalchemy import select, text

from app.core.db import get_session_factory
from app.core.security import create_access_token, hash_password
from app.modules.assets.models import DeviceStatus
from app.modules.auth.models import Role, User
from app.worker.tasks import (
    deliver_event_outbox,
    evaluate_alarm_rules,
    expire_timed_out_commands,
    process_command_ack,
    sign_webhook_payload,
)


async def _make_user(username: str, role_name: str, is_superuser: bool = True) -> str:
    factory = get_session_factory()
    async with factory() as db:
        role = await db.scalar(select(Role).where(Role.name == role_name))
        assert role is not None
        user = User(
            username=username,
            email=f"{username}@greenrich.test",
            password_hash=hash_password("TestPassword!123"),
            is_active=True,
            is_superuser=is_superuser,
            roles=[role],
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return create_access_token(
            subject=str(user.id),
            username=user.username,
            roles=[role.name],
            permissions=[p.code for p in role.permissions],
            site_ids=None if is_superuser else [],
            is_superuser=is_superuser,
        )


async def test_commands_alarms_events_and_worker(
    client: AsyncClient, monkeypatch: Any
) -> None:
    suffix = uuid4().hex[:8]
    token = await _make_user(f"eng_{suffix}", "admin", is_superuser=True)
    headers = {"Authorization": f"Bearer {token}"}

    # Create site & device
    site_resp = await client.post(
        "/api/v1/sites",
        headers=headers,
        json={"code": f"CMD-{suffix}", "site_key": f"cmd_{suffix}", "name": "Cmd Site"},
    )
    assert site_resp.status_code == 201
    site_id = site_resp.json()["id"]

    dt_resp = await client.get("/api/v1/device-types", headers=headers)
    dt_id = dt_resp.json()[0]["id"]

    dev_resp = await client.post(
        "/api/v1/devices",
        headers=headers,
        json={
            "site_id": site_id,
            "device_type_id": dt_id,
            "device_key": "INV-CMD",
            "name": "Inverter Cmd",
        },
    )
    assert dev_resp.status_code == 201
    device_id = dev_resp.json()["id"]

    # Offline device -> 409
    offline_resp = await client.post(
        f"/api/v1/control/devices/{device_id}/command",
        headers=headers,
        json={"command": "set_frequency", "payload": {"frequency_hz": 45}},
    )
    assert offline_resp.status_code == 409

    # Mark device ONLINE
    factory = get_session_factory()
    async with factory() as db:
        st = await db.get(DeviceStatus, device_id)
        assert st is not None
        st.status = "ONLINE"
        st.last_seen_at = datetime.now(UTC)
        await db.commit()

    # Disabled critical command -> 403
    disabled_resp = await client.post(
        f"/api/v1/control/devices/{device_id}/command",
        headers=headers,
        json={"command": "reboot", "payload": {}, "confirm": True},
    )
    assert disabled_resp.status_code == 403

    # Invalid JSON Schema payload -> 422
    bad_schema_resp = await client.post(
        f"/api/v1/control/devices/{device_id}/command",
        headers=headers,
        json={"command": "set_frequency", "payload": {"frequency_hz": 999}},
    )
    assert bad_schema_resp.status_code == 422

    # Valid command with mocked MQTT publish + Idempotency-Key
    published: list[tuple[str, dict[str, Any], int, bool]] = []

    async def _fake_publish(
        topic: str, payload: dict[str, Any], *, qos: int = 1, retain: bool = False
    ) -> None:
        published.append((topic, payload, qos, retain))

    monkeypatch.setattr("app.modules.control.router.publish_mqtt_message", _fake_publish)

    cmd_headers = {**headers, "Idempotency-Key": f"idem-{suffix}"}
    cmd_resp = await client.post(
        f"/api/v1/control/devices/{device_id}/command",
        headers=cmd_headers,
        json={"command": "set_frequency", "payload": {"frequency_hz": 48.5}},
    )
    assert cmd_resp.status_code == 202
    cmd_data = cmd_resp.json()
    assert cmd_data["state"] == "sent"
    assert len(published) == 1
    assert published[0][0] == f"iiot/cmd_{suffix}/INV-CMD/cmd"
    assert published[0][2] == 1
    assert published[0][3] is False

    # Same Idempotency-Key returns same command without re-publishing
    cmd_resp_dup = await client.post(
        f"/api/v1/control/devices/{device_id}/command",
        headers=cmd_headers,
        json={"command": "set_frequency", "payload": {"frequency_hz": 48.5}},
    )
    assert cmd_resp_dup.status_code == 202
    assert cmd_resp_dup.json()["id"] == cmd_data["id"]
    assert len(published) == 1

    # Worker processes command ack
    async with factory() as db:
        acked = await process_command_ack(
            db, {"id": cmd_data["id"], "status": "succeeded", "applied_hz": 48.5}
        )
        assert acked is True

    get_cmd = await client.get(f"/api/v1/control/commands/{cmd_data['id']}", headers=headers)
    assert get_cmd.status_code == 200
    assert get_cmd.json()["state"] == "succeeded"

    # Worker expires timed-out commands
    cmd_resp2 = await client.post(
        f"/api/v1/control/devices/{device_id}/command",
        headers=headers,
        json={"command": "set_frequency", "payload": {"frequency_hz": 40}, "ttl_seconds": 5},
    )
    assert cmd_resp2.status_code == 202
    cmd2_id = cmd_resp2.json()["id"]
    async with factory() as db:
        await db.execute(
            text("UPDATE app.commands SET expires_at = :past WHERE id = :cid"),
            {"past": datetime.now(UTC) - timedelta(seconds=10), "cid": cmd2_id},
        )
        await db.commit()
        expired_count = await expire_timed_out_commands(db)
        assert expired_count >= 1

    get_cmd2 = await client.get(f"/api/v1/control/commands/{cmd2_id}", headers=headers)
    assert get_cmd2.json()["state"] == "timed_out"

    # Alarm rule + worker evaluation + ack
    rule_resp = await client.post(
        "/api/v1/alarm-rules",
        headers=headers,
        json={
            "site_id": site_id,
            "device_id": device_id,
            "name": "High Inverter Temp",
            "metric_key": "inverter_temperature",
            "operator": "gte",
            "threshold": 75.0,
            "severity": "critical",
        },
    )
    assert rule_resp.status_code == 201

    async with factory() as db:
        await db.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS public.mqtt_consumer (
                    time timestamptz NOT NULL,
                    topic text NOT NULL,
                    data_inverter_temperature double precision
                )
                """
            )
        )
        await db.execute(
            text(
                "INSERT INTO public.mqtt_consumer (time, topic, data_inverter_temperature) "
                "VALUES (:t, :topic, 82.0)"
            ),
            {"t": datetime.now(UTC), "topic": f"cmd_{suffix}/INV-CMD"},
        )
        await db.commit()
        triggered = await evaluate_alarm_rules(db)
        assert triggered >= 1

    alarms_resp = await client.get(f"/api/v1/alarms?site_id={site_id}", headers=headers)
    assert alarms_resp.status_code == 200
    alarms = alarms_resp.json()["items"]
    assert len(alarms) >= 1
    alarm_id = alarms[0]["id"]

    ack_resp = await client.post(f"/api/v1/alarms/{alarm_id}/ack", headers=headers)
    assert ack_resp.status_code == 200
    assert ack_resp.json()["status"] == "acknowledged"

    # Events + duplicate ignore + signed webhook delivery
    wh_resp = await client.post(
        "/api/v1/webhooks",
        headers=headers,
        json={
            "name": "Test Receiver",
            "url": "https://webhook.test/events",
            "secret": "super-secret-webhook-key",
            "event_types": ["inverter.fault"],
            "site_id": site_id,
        },
    )
    assert wh_resp.status_code == 201

    ev_id = f"ev-{suffix}"
    ev_resp = await client.post(
        "/api/v1/events",
        headers=headers,
        json={
            "id": ev_id,
            "type": "inverter.fault",
            "version": "1.0",
            "source": "dev-backend-test",
            "site_id": site_id,
            "data": {"code": "E01"},
        },
    )
    assert ev_resp.status_code == 202
    assert ev_resp.json()["deduped"] is False

    ev_dup = await client.post(
        "/api/v1/events",
        headers=headers,
        json={
            "id": ev_id,
            "type": "inverter.fault",
            "version": "1.0",
            "source": "dev-backend-test",
            "site_id": site_id,
            "data": {"code": "E01"},
        },
    )
    assert ev_dup.status_code == 202
    assert ev_dup.json()["deduped"] is True

    # Deliver outbox with mock HTTPX transport
    captured_requests: list[httpx.Request] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        return httpx.Response(200, json={"ok": True})

    async with (
        httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as mock_http,
        factory() as db,
    ):
        delivered = await deliver_event_outbox(db, http_client=mock_http)
        assert delivered >= 1

    assert len(captured_requests) >= 1
    req = captured_requests[-1]
    expected_sig = sign_webhook_payload("super-secret-webhook-key", req.content)
    assert req.headers["x-greenrich-signature"] == expected_sig
