from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from httpx import AsyncClient
from sqlalchemy import select, text

from app.core.db import get_session_factory
from app.core.security import create_access_token, hash_password
from app.modules.auth.models import Role, User


async def _create_test_user(
    *, username: str, role_name: str, is_superuser: bool = False
) -> tuple[UUID, str]:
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
        perms = [p.code for p in role.permissions]
        token = create_access_token(
            subject=str(user.id),
            username=user.username,
            roles=[role.name],
            permissions=perms,
            site_ids=None if is_superuser else [],
            is_superuser=is_superuser,
        )
        return user.id, token


async def test_login_refresh_rotation_and_reuse_revocation(client: AsyncClient) -> None:
    uname = f"rotator_{uuid4().hex[:8]}"
    await _create_test_user(username=uname, role_name="operator")

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"username": uname, "password": "TestPassword!123"},
    )
    assert login_resp.status_code == 200
    t1 = login_resp.json()

    # Rotate once
    ref1 = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": t1["refresh_token"]},
    )
    assert ref1.status_code == 200
    t2 = ref1.json()
    assert t2["refresh_token"] != t1["refresh_token"]

    # Reuse old token -> 401 and revokes family
    reuse = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": t1["refresh_token"]},
    )
    assert reuse.status_code == 401

    # Newer token in the same family is now also revoked -> 401
    after_revoke = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": t2["refresh_token"]},
    )
    assert after_revoke.status_code == 401


async def test_assets_telemetry_and_solar_flow(client: AsyncClient) -> None:
    suffix = uuid4().hex[:8]
    _, admin_token = await _create_test_user(
        username=f"admin_{suffix}", role_name="admin", is_superuser=True
    )
    headers = {"Authorization": f"Bearer {admin_token}"}

    # Create site
    site_key = f"site_{suffix}"
    site_resp = await client.post(
        "/api/v1/sites",
        headers=headers,
        json={
            "code": f"GR-TEST-{suffix}",
            "site_key": site_key,
            "name": "Alpha Solar Pump",
            "capacity_kw": 15.0,
        },
    )
    assert site_resp.status_code == 201
    site_id = site_resp.json()["id"]

    # Fetch seeded device type
    dt_resp = await client.get("/api/v1/device-types", headers=headers)
    assert dt_resp.status_code == 200
    dt_id = dt_resp.json()[0]["id"]

    # Create device
    dev_resp = await client.post(
        "/api/v1/devices",
        headers=headers,
        json={
            "site_id": site_id,
            "device_type_id": dt_id,
            "device_key": "INV-01",
            "name": "Inverter 01",
        },
    )
    assert dev_resp.status_code == 201
    device_id = dev_resp.json()["id"]
    assert dev_resp.json()["mqtt_topic"] == f"{site_key}/INV-01"

    # Seed public.mqtt_consumer rows for this device
    now = datetime.now(UTC)
    factory = get_session_factory()
    async with factory() as db:
        await db.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS public.mqtt_consumer (
                    time timestamptz NOT NULL,
                    host text,
                    topic text NOT NULL,
                    data_pv_power double precision,
                    data_motor_power double precision,
                    data_pv_voltage double precision,
                    data_pv_current double precision,
                    data_dc_bus_voltage double precision,
                    data_ac_output_voltage double precision,
                    data_ac_output_current double precision,
                    data_output_frequency double precision,
                    data_current_water_flow double precision,
                    data_rotor_speed double precision,
                    data_inverter_temperature double precision,
                    data_hours_of_operation double precision,
                    data_current_day_peak_power double precision,
                    data_current_day_running_time double precision
                )
                """
            )
        )
        await db.execute(
            text(
                """
                INSERT INTO public.mqtt_consumer (
                    time, topic, data_pv_power, data_motor_power, data_current_water_flow,
                    data_inverter_temperature, data_current_day_peak_power,
                    data_current_day_running_time
                ) VALUES
                (:t1, :topic, 8.5, 7.2, 22.0, 48.5, 10.2, 3.5),
                (:t2, :topic, 9.5, 8.0, 25.0, 50.0, 10.2, 4.0)
                """
            ),
            {
                "t1": now - timedelta(minutes=10),
                "t2": now - timedelta(seconds=15),
                "topic": f"{site_key}/INV-01",
            },
        )
        await db.commit()

    # Latest telemetry
    latest = await client.get(f"/api/v1/telemetry/latest?site_id={site_id}", headers=headers)
    assert latest.status_code == 200
    items = latest.json()
    assert len(items) == 1
    assert items[0]["status"] == "ONLINE"
    metrics_map = {m["key"]: m["value"] for m in items[0]["metrics"]}
    assert metrics_map["pv_power"] == 9.5
    assert metrics_map["inverter_temperature"] == 50.0

    # History telemetry
    start_iso = (now - timedelta(hours=1)).isoformat().replace("+00:00", "Z")
    end_iso = now.isoformat().replace("+00:00", "Z")
    hist = await client.get(
        f"/api/v1/telemetry/history?device_id={device_id}"
        f"&metrics=pv_power,inverter_temperature&start={start_iso}&end={end_iso}&interval=5m",
        headers=headers,
    )
    assert hist.status_code == 200
    assert len(hist.json()["points"]) >= 1

    # > 8 metrics rejected (422)
    too_many_metrics = ",".join(["pv_power"] * 9)
    bad_m = await client.get(
        f"/api/v1/telemetry/history?device_id={device_id}"
        f"&metrics={too_many_metrics}&start={start_iso}&end={end_iso}&interval=5m",
        headers=headers,
    )
    assert bad_m.status_code == 422

    # > 2000 points rejected (422)
    old_start = (now - timedelta(days=3)).isoformat().replace("+00:00", "Z")
    bad_p = await client.get(
        f"/api/v1/telemetry/history?device_id={device_id}"
        f"&metrics=pv_power&start={old_start}&end={end_iso}&interval=1m",
        headers=headers,
    )
    assert bad_p.status_code == 422

    # Solar summary
    summary = await client.get(f"/api/v1/solar/sites/{site_id}/summary", headers=headers)
    assert summary.status_code == 200
    sdata = summary.json()
    assert sdata["online_count"] == 1
    assert sdata["pv_power_kw"] == 9.5
    assert sdata["water_flow_m3h"] == 25.0

    # Solar energy
    energy = await client.get(
        f"/api/v1/solar/sites/{site_id}/energy?start={start_iso}&end={end_iso}&interval=1h",
        headers=headers,
    )
    assert energy.status_code == 200
    assert energy.json()["total_energy_kwh"] > 0

    # Scoped user gets 404 for site outside scope
    _, scoped_token = await _create_test_user(username=f"viewer_{suffix}", role_name="viewer")
    denied = await client.get(
        f"/api/v1/sites/{site_id}",
        headers={"Authorization": f"Bearer {scoped_token}"},
    )
    assert denied.status_code == 404
