"""Create app.sites, device_types, devices, metric_definitions, and device_status.

Revision ID: 0003_assets_telemetry
Revises: 0002_auth_rbac_audit
Create Date: 2026-12-31 11:20:00+00:00
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003_assets_telemetry"
down_revision: str | Sequence[str] | None = "0002_auth_rbac_audit"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFAULT_INVERTER_METRICS: list[dict[str, object]] = [
    {
        "key": "pv_power",
        "column_name": "data_pv_power",
        "label": "PV Power",
        "unit": "kW",
        "min_value": 0.0,
        "max_value": 15.0,
        "warn_threshold": None,
        "crit_threshold": None,
        "digits": 2,
    },
    {
        "key": "motor_power",
        "column_name": "data_motor_power",
        "label": "Motor Power",
        "unit": "kW",
        "min_value": 0.0,
        "max_value": 15.0,
        "warn_threshold": None,
        "crit_threshold": None,
        "digits": 2,
    },
    {
        "key": "pv_voltage",
        "column_name": "data_pv_voltage",
        "label": "PV Voltage",
        "unit": "V",
        "min_value": 0.0,
        "max_value": 800.0,
        "warn_threshold": None,
        "crit_threshold": None,
        "digits": 1,
    },
    {
        "key": "pv_current",
        "column_name": "data_pv_current",
        "label": "PV Current",
        "unit": "A",
        "min_value": 0.0,
        "max_value": 30.0,
        "warn_threshold": None,
        "crit_threshold": None,
        "digits": 2,
    },
    {
        "key": "dc_bus_voltage",
        "column_name": "data_dc_bus_voltage",
        "label": "DC Bus Voltage",
        "unit": "V",
        "min_value": 0.0,
        "max_value": 850.0,
        "warn_threshold": None,
        "crit_threshold": None,
        "digits": 1,
    },
    {
        "key": "ac_output_voltage",
        "column_name": "data_ac_output_voltage",
        "label": "AC Output Voltage",
        "unit": "V",
        "min_value": 0.0,
        "max_value": 480.0,
        "warn_threshold": None,
        "crit_threshold": None,
        "digits": 1,
    },
    {
        "key": "ac_output_current",
        "column_name": "data_ac_output_current",
        "label": "AC Output Current",
        "unit": "A",
        "min_value": 0.0,
        "max_value": 30.0,
        "warn_threshold": None,
        "crit_threshold": None,
        "digits": 2,
    },
    {
        "key": "output_frequency",
        "column_name": "data_output_frequency",
        "label": "Output Frequency",
        "unit": "Hz",
        "min_value": 0.0,
        "max_value": 60.0,
        "warn_threshold": None,
        "crit_threshold": None,
        "digits": 2,
    },
    {
        "key": "water_flow",
        "column_name": "data_current_water_flow",
        "label": "Water Flow",
        "unit": "m³/h",
        "min_value": 0.0,
        "max_value": 50.0,
        "warn_threshold": None,
        "crit_threshold": None,
        "digits": 1,
    },
    {
        "key": "rotor_speed",
        "column_name": "data_rotor_speed",
        "label": "Rotor Speed",
        "unit": "RPM",
        "min_value": 0.0,
        "max_value": 3600.0,
        "warn_threshold": None,
        "crit_threshold": None,
        "digits": 0,
    },
    {
        "key": "inverter_temperature",
        "column_name": "data_inverter_temperature",
        "label": "Inverter Temp",
        "unit": "°C",
        "min_value": 0.0,
        "max_value": 90.0,
        "warn_threshold": 60.0,
        "crit_threshold": 75.0,
        "digits": 1,
    },
    {
        "key": "hours_of_operation",
        "column_name": "data_hours_of_operation",
        "label": "Operating Hours",
        "unit": "h",
        "min_value": 0.0,
        "max_value": 10000.0,
        "warn_threshold": None,
        "crit_threshold": None,
        "digits": 0,
    },
]


def upgrade() -> None:
    op.create_table(
        "sites",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(64), nullable=False, unique=True),
        sa.Column("site_key", sa.String(64), nullable=False, unique=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("site_type", sa.String(32), nullable=False, server_default="AGRO_PV"),
        sa.Column("capacity_kw", sa.Float(), nullable=False, server_default="0"),
        sa.Column("country", sa.String(64), nullable=False, server_default="Thailand"),
        sa.Column("region", sa.String(64), nullable=False, server_default=""),
        sa.Column("province", sa.String(64), nullable=False, server_default=""),
        sa.Column("district", sa.String(64), nullable=False, server_default=""),
        sa.Column("subdistrict", sa.String(64), nullable=False, server_default=""),
        sa.Column("lat", sa.Float(), nullable=True),
        sa.Column("lng", sa.Float(), nullable=True),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="Asia/Bangkok"),
        sa.Column(
            "metadata",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="app",
    )
    op.create_index("ix_app_sites_code", "sites", ["code"], schema="app")
    op.create_index("ix_app_sites_site_key", "sites", ["site_key"], schema="app")

    op.create_table(
        "device_types",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(64), nullable=False, unique=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("category", sa.String(32), nullable=False, server_default="INVERTER"),
        sa.Column("description", sa.String(500), nullable=False, server_default=""),
        sa.Column(
            "allowed_commands",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="app",
    )

    op.create_table(
        "devices",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "site_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app.sites.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "device_type_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app.device_types.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("device_key", sa.String(64), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("mqtt_topic", sa.String(255), nullable=False),
        sa.Column("serial_number", sa.String(120), nullable=False, server_default=""),
        sa.Column("firmware", sa.String(64), nullable=False, server_default=""),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "metadata",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("site_id", "device_key", name="uq_devices_site_device_key"),
        schema="app",
    )
    op.create_index("ix_app_devices_site_id", "devices", ["site_id"], schema="app")
    op.create_index("ix_app_devices_mqtt_topic", "devices", ["mqtt_topic"], schema="app")

    op.create_table(
        "metric_definitions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "device_type_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app.device_types.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("key", sa.String(64), nullable=False),
        sa.Column("column_name", sa.String(128), nullable=False),
        sa.Column("label", sa.String(120), nullable=False),
        sa.Column("unit", sa.String(32), nullable=False, server_default=""),
        sa.Column("min_value", sa.Float(), nullable=True),
        sa.Column("max_value", sa.Float(), nullable=True),
        sa.Column("warn_threshold", sa.Float(), nullable=True),
        sa.Column("crit_threshold", sa.Float(), nullable=True),
        sa.Column("digits", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("device_type_id", "key", name="uq_metric_defs_type_key"),
        schema="app",
    )

    op.create_table(
        "device_status",
        sa.Column(
            "device_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app.devices.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("status", sa.String(20), nullable=False, server_default="OFFLINE"),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_topic", sa.String(255), nullable=False, server_default=""),
        sa.Column(
            "details",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="app",
    )

    # Seed default solar_pump_inverter device type and its 12 telemetry metric definitions
    dt_id = uuid4()
    dt_table = sa.table(
        "device_types",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("code", sa.String),
        sa.column("name", sa.String),
        sa.column("category", sa.String),
        sa.column("description", sa.String),
        sa.column("allowed_commands", postgresql.JSONB),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
        schema="app",
    )
    op.bulk_insert(
        dt_table,
        [
            {
                "id": dt_id,
                "code": "solar_pump_inverter",
                "name": "Solar Pump Inverter",
                "category": "INVERTER",
                "description": "Default MQTT/Telegraf solar pump inverter",
                "allowed_commands": [
                    {
                        "name": "set_frequency",
                        "critical": False,
                        "enabled": True,
                        "schema": {
                            "type": "object",
                            "properties": {
                                "frequency_hz": {"type": "number", "minimum": 0, "maximum": 60}
                            },
                            "required": ["frequency_hz"],
                            "additionalProperties": False,
                        },
                    },
                    {
                        "name": "inverter_start",
                        "critical": True,
                        "enabled": False,
                        "schema": {"type": "object", "additionalProperties": False},
                    },
                    {
                        "name": "inverter_stop",
                        "critical": True,
                        "enabled": False,
                        "schema": {"type": "object", "additionalProperties": False},
                    },
                    {
                        "name": "reboot",
                        "critical": True,
                        "enabled": False,
                        "schema": {"type": "object", "additionalProperties": False},
                    },
                ],
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
        ],
    )

    md_table = sa.table(
        "metric_definitions",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("device_type_id", postgresql.UUID(as_uuid=True)),
        sa.column("key", sa.String),
        sa.column("column_name", sa.String),
        sa.column("label", sa.String),
        sa.column("unit", sa.String),
        sa.column("min_value", sa.Float),
        sa.column("max_value", sa.Float),
        sa.column("warn_threshold", sa.Float),
        sa.column("crit_threshold", sa.Float),
        sa.column("digits", sa.Integer),
        sa.column("created_at", sa.DateTime(timezone=True)),
        schema="app",
    )
    op.bulk_insert(
        md_table,
        [
            {
                "id": uuid4(),
                "device_type_id": dt_id,
                **m,
                "created_at": datetime.now(UTC),
            }
            for m in DEFAULT_INVERTER_METRICS
        ],
    )


def downgrade() -> None:
    for table in ("device_status", "metric_definitions", "devices", "device_types", "sites"):
        op.drop_table(table, schema="app")
