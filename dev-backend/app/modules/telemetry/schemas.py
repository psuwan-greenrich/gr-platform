from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class MetricValueOut(BaseModel):
    key: str
    label: str
    unit: str
    value: float | None
    warn_threshold: float | None = None
    crit_threshold: float | None = None


class DeviceLatestTelemetryOut(BaseModel):
    device_id: UUID
    device_key: str
    site_id: UUID
    mqtt_topic: str
    status: str
    last_seen_at: datetime | None
    metrics: list[MetricValueOut]


class HistoryPointOut(BaseModel):
    time: datetime
    values: dict[str, float | None]


class TelemetryHistoryOut(BaseModel):
    device_id: UUID
    mqtt_topic: str
    interval: str
    start: datetime
    end: datetime
    metrics: list[str]
    points: list[HistoryPointOut]
