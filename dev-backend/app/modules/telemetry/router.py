import math
import re
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import bindparam, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_db
from app.modules.assets.models import Device, MetricDefinition
from app.modules.auth.deps import Principal, require_permission, require_site_access
from app.modules.telemetry.schemas import (
    DeviceLatestTelemetryOut,
    HistoryPointOut,
    MetricValueOut,
    TelemetryHistoryOut,
)

router = APIRouter(prefix="/telemetry", tags=["telemetry"])

_IDENT_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")
_INTERVAL_MAP: dict[str, tuple[str, int]] = {
    "1m": ("1 minute", 60),
    "5m": ("5 minutes", 300),
    "1h": ("1 hour", 3600),
    "1d": ("1 day", 86400),
}
MAX_HISTORY_METRICS = 8
MAX_HISTORY_POINTS = 2000


def safe_telemetry_table() -> str:
    """Return validated telemetry table name from settings."""
    table = get_settings().telemetry_table.strip()
    if not _IDENT_RE.match(table):
        raise HTTPException(status_code=500, detail="Invalid telemetry table configuration")
    return table


def safe_column_name(col: str) -> str:
    """Validate a PostgreSQL column identifier."""
    if not _IDENT_RE.match(col):
        raise HTTPException(status_code=422, detail=f"Invalid metric column name: {col}")
    return col


def _compute_device_status(
    last_seen: datetime | None,
    inverter_temp: float | None,
    offline_threshold_sec: int,
) -> str:
    if last_seen is None:
        return "OFFLINE"
    age_sec = (datetime.now(UTC) - last_seen).total_seconds()
    if age_sec > offline_threshold_sec:
        return "OFFLINE"
    if inverter_temp is not None:
        if inverter_temp >= 75.0:
            return "CRITICAL"
        if inverter_temp >= 60.0:
            return "WARNING"
    return "ONLINE"


async def _load_metrics_for_type(
    db: AsyncSession, device_type_id: UUID
) -> list[MetricDefinition]:
    rows = list(
        await db.scalars(
            select(MetricDefinition)
            .where(
                (MetricDefinition.device_type_id == device_type_id)
                | (MetricDefinition.device_type_id.is_(None))
            )
            .order_by(MetricDefinition.key)
        )
    )
    return rows


@router.get("/latest", response_model=list[DeviceLatestTelemetryOut])
async def get_latest_telemetry(
    site_id: UUID | None = None,
    device_id: UUID | None = None,
    principal: Principal = Depends(require_permission("platform:telemetry:read")),
    db: AsyncSession = Depends(get_db),
) -> list[DeviceLatestTelemetryOut]:
    """Return latest telemetry snapshot per device from read-only mqtt_consumer."""
    stmt = select(Device).order_by(Device.device_key)
    if device_id is not None:
        stmt = stmt.where(Device.id == device_id)
    if site_id is not None:
        require_site_access(principal, site_id)
        stmt = stmt.where(Device.site_id == site_id)
    elif not principal.is_superuser and principal.site_ids is not None:
        stmt = stmt.where(Device.site_id.in_(list(principal.site_ids)))

    devices = list(await db.scalars(stmt))
    if device_id is not None and not devices:
        raise HTTPException(status_code=404, detail="Device not found")
    for d in devices:
        require_site_access(principal, d.site_id)

    if not devices:
        return []

    settings = get_settings()
    table = safe_telemetry_table()

    # Load metric definitions per device_type_id
    type_ids = {d.device_type_id for d in devices}
    defs_by_type: dict[UUID, list[MetricDefinition]] = {}
    all_columns: set[str] = {"time", "topic"}
    for tid in type_ids:
        mdefs = await _load_metrics_for_type(db, tid)
        defs_by_type[tid] = mdefs
        for m in mdefs:
            all_columns.add(safe_column_name(m.column_name))

    col_sql = ", ".join(sorted(all_columns))
    topics = [d.mqtt_topic for d in devices]
    latest_by_topic: dict[str, dict[str, Any]] = {}

    if topics:
        sql = text(
            f"SELECT DISTINCT ON (topic) {col_sql} "
            f"FROM {table} "
            f"WHERE topic IN :topics "
            f"ORDER BY topic, time DESC"
        ).bindparams(bindparam("topics", expanding=True))
        try:
            result = await db.execute(sql, {"topics": topics})
            for row in result.mappings():
                latest_by_topic[str(row["topic"])] = dict(row)
        except Exception:
            # If mqtt_consumer has not been created by Telegraf yet, return OFFLINE snapshots.
            latest_by_topic = {}

    out: list[DeviceLatestTelemetryOut] = []
    for d in devices:
        telemetry_row = latest_by_topic.get(d.mqtt_topic, {})
        last_seen: datetime | None = telemetry_row.get("time")
        mdefs = defs_by_type.get(d.device_type_id, [])
        metric_values: list[MetricValueOut] = []
        inv_temp: float | None = None
        for m in mdefs:
            raw_val = telemetry_row.get(m.column_name)
            val = round(float(raw_val), m.digits) if raw_val is not None else None
            if m.key == "inverter_temperature" and val is not None:
                inv_temp = val
            metric_values.append(
                MetricValueOut(
                    key=m.key,
                    label=m.label,
                    unit=m.unit,
                    value=val,
                    warn_threshold=m.warn_threshold,
                    crit_threshold=m.crit_threshold,
                )
            )
        status = _compute_device_status(last_seen, inv_temp, settings.offline_threshold_seconds)
        out.append(
            DeviceLatestTelemetryOut(
                device_id=d.id,
                device_key=d.device_key,
                site_id=d.site_id,
                mqtt_topic=d.mqtt_topic,
                status=status,
                last_seen_at=last_seen,
                metrics=metric_values,
            )
        )
    return out


@router.get("/history", response_model=TelemetryHistoryOut)
async def get_telemetry_history(
    device_id: UUID,
    metrics: str = Query(..., description="Comma-separated metric keys (max 8)"),
    start: datetime = Query(...),
    end: datetime = Query(...),
    interval: Literal["1m", "5m", "1h", "1d"] = "5m",
    principal: Principal = Depends(require_permission("platform:telemetry:read")),
    db: AsyncSession = Depends(get_db),
) -> TelemetryHistoryOut:
    """Return time-bucketed telemetry history (max 8 metrics, max 2,000 points)."""
    if end <= start:
        raise HTTPException(status_code=422, detail="'end' must be after 'start'")

    metric_keys = [m.strip() for m in metrics.split(",") if m.strip()]
    if not metric_keys:
        raise HTTPException(status_code=422, detail="At least one metric key is required")
    if len(metric_keys) > MAX_HISTORY_METRICS:
        raise HTTPException(
            status_code=422,
            detail=f"At most {MAX_HISTORY_METRICS} metrics may be requested at once",
        )

    pg_interval, step_seconds = _INTERVAL_MAP[interval]
    expected_points = math.ceil((end - start).total_seconds() / step_seconds)
    if expected_points > MAX_HISTORY_POINTS:
        raise HTTPException(
            status_code=422,
            detail=f"Requested range exceeds {MAX_HISTORY_POINTS} points ({expected_points})",
        )

    device = await db.get(Device, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    require_site_access(principal, device.site_id)

    mdefs = await _load_metrics_for_type(db, device.device_type_id)
    defs_by_key = {m.key: m for m in mdefs}
    selected: list[MetricDefinition] = []
    for key in metric_keys:
        if key not in defs_by_key:
            raise HTTPException(status_code=422, detail=f"Unknown metric key: {key}")
        selected.append(defs_by_key[key])

    table = safe_telemetry_table()
    agg_parts = [
        f"AVG({safe_column_name(m.column_name)}) AS m_{idx}"
        for idx, m in enumerate(selected)
    ]
    sql = text(
        f"SELECT time_bucket(CAST(:bucket AS interval), time) AS bucket, "
        f"{', '.join(agg_parts)} "
        f"FROM {table} "
        f"WHERE topic = :topic AND time >= :start_ts AND time <= :end_ts "
        f"GROUP BY bucket "
        f"ORDER BY bucket ASC "
        f"LIMIT :max_points"
    )
    result = await db.execute(
        sql,
        {
            "bucket": timedelta(seconds=step_seconds),
            "topic": device.mqtt_topic,
            "start_ts": start,
            "end_ts": end,
            "max_points": MAX_HISTORY_POINTS,
        },
    )

    points: list[HistoryPointOut] = []
    for row in result.mappings():
        values: dict[str, float | None] = {}
        for idx, m in enumerate(selected):
            raw_val = row[f"m_{idx}"]
            values[m.key] = round(float(raw_val), m.digits) if raw_val is not None else None
        points.append(HistoryPointOut(time=row["bucket"], values=values))

    return TelemetryHistoryOut(
        device_id=device.id,
        mqtt_topic=device.mqtt_topic,
        interval=interval,
        start=start,
        end=end,
        metrics=[m.key for m in selected],
        points=points,
    )
