import math
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import bindparam, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_db
from app.modules.assets.models import Device, Site
from app.modules.auth.deps import Principal, require_permission, require_site_access
from app.modules.telemetry.router import MAX_HISTORY_POINTS, safe_telemetry_table

router = APIRouter(prefix="/solar", tags=["solar"])


class SolarSiteSummaryOut(BaseModel):
    site_id: UUID
    site_name: str
    capacity_kw: float
    device_count: int
    online_count: int
    warning_count: int
    critical_count: int
    offline_count: int
    pv_power_kw: float
    motor_power_kw: float
    water_flow_m3h: float
    daily_peak_power_kw: float
    daily_running_hours: float
    last_telemetry_at: datetime | None


class EnergyBucketOut(BaseModel):
    time: datetime
    avg_pv_power_kw: float
    energy_kwh: float


class SolarEnergyOut(BaseModel):
    site_id: UUID
    interval: str
    start: datetime
    end: datetime
    total_energy_kwh: float
    buckets: list[EnergyBucketOut]


@router.get("/sites/{site_id}/summary", response_model=SolarSiteSummaryOut)
async def get_solar_site_summary(
    site_id: UUID,
    principal: Principal = Depends(require_permission("platform:solar:read")),
    db: AsyncSession = Depends(get_db),
) -> SolarSiteSummaryOut:
    """Return real-time solar power, water flow, and device status summary for a site."""
    require_site_access(principal, site_id)
    site = await db.get(Site, site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found")

    devices = list(await db.scalars(select(Device).where(Device.site_id == site_id)))
    topics = [d.mqtt_topic for d in devices]
    settings = get_settings()
    table = safe_telemetry_table()

    pv_power = 0.0
    motor_power = 0.0
    water_flow = 0.0
    peak_power = 0.0
    running_hours = 0.0
    online = warning = critical = offline = 0
    latest_at: datetime | None = None

    latest_by_topic: dict[str, dict[str, Any]] = {}
    if topics:
        sql = text(
            f"SELECT DISTINCT ON (topic) "
            f"topic, time, data_pv_power, data_motor_power, data_current_water_flow, "
            f"data_current_day_peak_power, data_current_day_running_time, "
            f"data_inverter_temperature "
            f"FROM {table} "
            f"WHERE topic IN :topics "
            f"ORDER BY topic, time DESC"
        ).bindparams(bindparam("topics", expanding=True))
        try:
            res = await db.execute(sql, {"topics": topics})
            for row in res.mappings():
                latest_by_topic[str(row["topic"])] = dict(row)
        except Exception:
            latest_by_topic = {}

    now = datetime.now(UTC)
    for d in devices:
        telemetry_row = latest_by_topic.get(d.mqtt_topic)
        if not telemetry_row:
            offline += 1
            continue
        ts = telemetry_row.get("time")
        if not isinstance(ts, datetime):
            offline += 1
            continue
        if latest_at is None or ts > latest_at:
            latest_at = ts
        age = (now - ts).total_seconds()
        temp = float(telemetry_row.get("data_inverter_temperature") or 0.0)
        if age > settings.offline_threshold_seconds:
            offline += 1
        elif temp >= 75.0:
            critical += 1
        elif temp >= 60.0:
            warning += 1
        else:
            online += 1

        pv_power += float(telemetry_row.get("data_pv_power") or 0.0)
        motor_power += float(telemetry_row.get("data_motor_power") or 0.0)
        water_flow += float(telemetry_row.get("data_current_water_flow") or 0.0)
        peak_power += float(telemetry_row.get("data_current_day_peak_power") or 0.0)
        running_hours = max(
            running_hours, float(telemetry_row.get("data_current_day_running_time") or 0.0)
        )

    return SolarSiteSummaryOut(
        site_id=site.id,
        site_name=site.name,
        capacity_kw=site.capacity_kw,
        device_count=len(devices),
        online_count=online,
        warning_count=warning,
        critical_count=critical,
        offline_count=offline,
        pv_power_kw=round(pv_power, 2),
        motor_power_kw=round(motor_power, 2),
        water_flow_m3h=round(water_flow, 2),
        daily_peak_power_kw=round(peak_power, 2),
        daily_running_hours=round(running_hours, 2),
        last_telemetry_at=latest_at,
    )


async def _compute_site_energy(
    *,
    site_id: UUID,
    start: datetime,
    end: datetime,
    interval: Literal["1h", "1d"],
    principal: Principal,
    db: AsyncSession,
) -> SolarEnergyOut:
    if end <= start:
        raise HTTPException(status_code=422, detail="'end' must be after 'start'")
    require_site_access(principal, site_id)
    site = await db.get(Site, site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found")

    pg_interval, hours_per_bucket = ("1 hour", 1.0) if interval == "1h" else ("1 day", 24.0)
    expected_points = math.ceil((end - start).total_seconds() / (hours_per_bucket * 3600))
    if expected_points > MAX_HISTORY_POINTS:
        raise HTTPException(
            status_code=422,
            detail=f"Requested range exceeds {MAX_HISTORY_POINTS} points",
        )

    devices = list(await db.scalars(select(Device).where(Device.site_id == site_id)))
    topics = [d.mqtt_topic for d in devices]
    buckets: list[EnergyBucketOut] = []
    total_kwh = 0.0

    if topics:
        table = safe_telemetry_table()
        sql = text(
            f"SELECT sub.time_b AS bucket, SUM(sub.avg_kw) AS site_avg_kw "
            f"FROM ("
            f"  SELECT time_bucket(CAST(:bucket AS interval), time) AS time_b, "
            f"  topic, AVG(data_pv_power) AS avg_kw "
            f"  FROM {table} "
            f"  WHERE topic IN :topics AND time >= :start_ts AND time <= :end_ts "
            f"  GROUP BY time_b, topic"
            f") sub "
            f"GROUP BY sub.time_b "
            f"ORDER BY sub.time_b ASC "
            f"LIMIT :max_points"
        ).bindparams(bindparam("topics", expanding=True))
        try:
            res = await db.execute(
                sql,
                {
                    "bucket": timedelta(hours=hours_per_bucket),
                    "topics": topics,
                    "start_ts": start,
                    "end_ts": end,
                    "max_points": MAX_HISTORY_POINTS,
                },
            )
            for row in res.mappings():
                avg_kw = float(row["site_avg_kw"] or 0.0)
                kwh = round(avg_kw * hours_per_bucket, 3)
                total_kwh += kwh
                buckets.append(
                    EnergyBucketOut(
                        time=row["bucket"],
                        avg_pv_power_kw=round(avg_kw, 3),
                        energy_kwh=kwh,
                    )
                )
        except Exception:
            buckets = []

    return SolarEnergyOut(
        site_id=site.id,
        interval=interval,
        start=start,
        end=end,
        total_energy_kwh=round(total_kwh, 3),
        buckets=buckets,
    )


@router.get("/sites/{site_id}/energy", response_model=SolarEnergyOut)
async def get_solar_site_energy(
    site_id: UUID,
    start: datetime = Query(...),
    end: datetime = Query(...),
    interval: Literal["1h", "1d"] = "1h",
    principal: Principal = Depends(require_permission("platform:solar:read")),
    db: AsyncSession = Depends(get_db),
) -> SolarEnergyOut:
    """Return bucketed solar PV energy production (kWh) for a site."""
    return await _compute_site_energy(
        site_id=site_id,
        start=start,
        end=end,
        interval=interval,
        principal=principal,
        db=db,
    )


@router.get("/energy", response_model=SolarEnergyOut)
async def get_solar_energy_query(
    site_id: UUID,
    start: datetime = Query(...),
    end: datetime = Query(...),
    interval: Literal["1h", "1d"] = "1h",
    principal: Principal = Depends(require_permission("platform:solar:read")),
    db: AsyncSession = Depends(get_db),
) -> SolarEnergyOut:
    """Alias for GET /solar/sites/{site_id}/energy."""
    return await _compute_site_energy(
        site_id=site_id,
        start=start,
        end=end,
        interval=interval,
        principal=principal,
        db=db,
    )
