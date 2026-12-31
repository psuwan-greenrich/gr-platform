from datetime import UTC, datetime
from uuid import uuid4

from httpx import AsyncClient
from sqlalchemy import text

from app.db import get_session_factory


async def test_device_management_and_db_discovery_scan(client: AsyncClient) -> None:
    login = await client.post(
        "/api/v1/auth/login",
        json={"username": "psuwan", "password": "@dmin4All"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # Check seeded device types (IIoT Gateway, Solar Pump Inverter, Solar Panel, etc.)
    dt_resp = await client.get("/api/v1/device-types", headers=headers)
    assert dt_resp.status_code == 200
    dt_by_code = {d["code"]: d["id"] for d in dt_resp.json()}
    assert {
        "iiot_gateway",
        "solar_pump_inverter",
        "solar_panel",
        "smart_meter",
        "weather_sensor",
        "netcam_4g",
    }.issubset(dt_by_code)

    # Seed public.mqtt_consumer with new incoming device telemetry
    suffix = uuid4().hex[:6]
    site_key = f"farm_{suffix}"
    inv_topic = f"{site_key}/INV-01"
    gw_topic = f"{site_key}/GW-01"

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
                    data_inverter_temperature double precision
                )
                """
            )
        )
        await db.execute(
            text(
                """
                INSERT INTO public.mqtt_consumer (
                    time, host, topic, data_pv_power, data_inverter_temperature
                ) VALUES
                (:now, 'edge-01', :inv_topic, 11.4, 47.2),
                (:now, 'edge-01', :gw_topic, NULL, NULL)
                """
            ),
            {"now": datetime.now(UTC), "inv_topic": inv_topic, "gw_topic": gw_topic},
        )
        await db.commit()

    # Scan for unregistered devices in database
    scan_resp = await client.get("/api/v1/scan/unregistered", headers=headers)
    assert scan_resp.status_code == 200
    found = {d["mqtt_topic"]: d for d in scan_resp.json()}
    assert inv_topic in found
    assert gw_topic in found
    assert found[inv_topic]["suggested_type_code"] == "solar_pump_inverter"
    assert found[gw_topic]["suggested_type_code"] == "iiot_gateway"

    # Register both discovered devices (auto-creating the project site)
    reg_resp = await client.post(
        "/api/v1/scan/register",
        headers=headers,
        json=[
            {
                "mqtt_topic": inv_topic,
                "device_type_id": dt_by_code["solar_pump_inverter"],
                "device_key": "INV-01",
                "name": "Pump Inverter 01",
                "auto_create_site": True,
            },
            {
                "mqtt_topic": gw_topic,
                "device_type_id": dt_by_code["iiot_gateway"],
                "device_key": "GW-01",
                "name": "Edge Gateway 01",
                "auto_create_site": True,
            },
        ],
    )
    assert reg_resp.status_code == 201
    assert reg_resp.json()["registered_count"] == 2
    assert all(d["status"] == "ONLINE" for d in reg_resp.json()["devices"])

    # Re-scan: those two topics must no longer appear as unregistered
    scan_after = await client.get("/api/v1/scan/unregistered", headers=headers)
    assert scan_after.status_code == 200
    remaining = {d["mqtt_topic"] for d in scan_after.json()}
    assert inv_topic not in remaining
    assert gw_topic not in remaining
