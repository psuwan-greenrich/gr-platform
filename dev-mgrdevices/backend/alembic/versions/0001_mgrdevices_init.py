"""Ensure app device tables exist and seed standard IIoT device types.

Revision ID: 0001_mgrdevices_init
Revises:
Create Date: 2026-12-31 14:35:00+00:00
"""

from collections.abc import Sequence
from uuid import uuid4

from alembic import op

revision: str = "0001_mgrdevices_init"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEVICE_TYPES = [
    ("iiot_gateway", "IIoT Edge Gateway", "GATEWAY", "4G/Ethernet MQTT edge gateway"),
    ("solar_pump_inverter", "Solar Pump Inverter", "INVERTER", "Solar pumping VFD / inverter"),
    ("solar_panel", "Solar PV Array / Panel", "SOLAR_PANEL", "PV string or panel monitor"),
    ("smart_meter", "Smart Power Meter", "METER", "AC/DC energy & power quality meter"),
    ("weather_sensor", "Environmental / Flow Sensor", "SENSOR", "Irradiance & flow sensor"),
    ("netcam_4g", "4G Surveillance Camera", "CAMERA", "RTSP/RTMP/SRT IP or 4G camera"),
]


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS app")
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS app.sites (
            id uuid PRIMARY KEY,
            code varchar(64) NOT NULL UNIQUE,
            site_key varchar(64) NOT NULL UNIQUE,
            name varchar(160) NOT NULL,
            site_type varchar(32) NOT NULL DEFAULT 'AGRO_PV',
            capacity_kw double precision NOT NULL DEFAULT 0,
            country varchar(64) NOT NULL DEFAULT 'Thailand',
            region varchar(64) NOT NULL DEFAULT '',
            province varchar(64) NOT NULL DEFAULT '',
            district varchar(64) NOT NULL DEFAULT '',
            subdistrict varchar(64) NOT NULL DEFAULT '',
            lat double precision,
            lng double precision,
            timezone varchar(64) NOT NULL DEFAULT 'Asia/Bangkok',
            metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS app.device_types (
            id uuid PRIMARY KEY,
            code varchar(64) NOT NULL UNIQUE,
            name varchar(120) NOT NULL,
            category varchar(32) NOT NULL DEFAULT 'INVERTER',
            description varchar(500) NOT NULL DEFAULT '',
            allowed_commands jsonb NOT NULL DEFAULT '[]'::jsonb,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS app.devices (
            id uuid PRIMARY KEY,
            site_id uuid NOT NULL REFERENCES app.sites(id) ON DELETE CASCADE,
            device_type_id uuid NOT NULL REFERENCES app.device_types(id) ON DELETE RESTRICT,
            device_key varchar(64) NOT NULL,
            name varchar(160) NOT NULL,
            mqtt_topic varchar(255) NOT NULL,
            serial_number varchar(120) NOT NULL DEFAULT '',
            firmware varchar(64) NOT NULL DEFAULT '',
            is_enabled boolean NOT NULL DEFAULT true,
            metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_devices_site_device_key UNIQUE (site_id, device_key)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS app.device_status (
            device_id uuid PRIMARY KEY REFERENCES app.devices(id) ON DELETE CASCADE,
            status varchar(20) NOT NULL DEFAULT 'OFFLINE',
            last_seen_at timestamptz,
            last_topic varchar(255) NOT NULL DEFAULT '',
            details jsonb NOT NULL DEFAULT '{}'::jsonb,
            updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    for code, name, cat, desc in DEVICE_TYPES:
        op.execute(
            f"""
            INSERT INTO app.device_types (
                id, code, name, category, description, allowed_commands, created_at, updated_at
            )
            VALUES (
                '{uuid4()}', '{code}', '{name}', '{cat}', '{desc}', '[]'::jsonb, now(), now()
            )
            ON CONFLICT (code) DO NOTHING
            """
        )


def downgrade() -> None:
    pass
