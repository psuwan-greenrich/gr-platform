from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class SiteCreate(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    site_key: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=160)
    site_type: str = Field(default="AGRO_PV", max_length=32)
    capacity_kw: float = Field(default=0.0, ge=0.0)
    country: str = Field(default="Thailand", max_length=64)
    region: str = Field(default="", max_length=64)
    province: str = Field(default="", max_length=64)
    district: str = Field(default="", max_length=64)
    subdistrict: str = Field(default="", max_length=64)
    lat: float | None = None
    lng: float | None = None
    timezone: str = Field(default="Asia/Bangkok", max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)


class SiteUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    site_type: str | None = Field(default=None, max_length=32)
    capacity_kw: float | None = Field(default=None, ge=0.0)
    country: str | None = Field(default=None, max_length=64)
    region: str | None = Field(default=None, max_length=64)
    province: str | None = Field(default=None, max_length=64)
    district: str | None = Field(default=None, max_length=64)
    subdistrict: str | None = Field(default=None, max_length=64)
    lat: float | None = None
    lng: float | None = None
    timezone: str | None = Field(default=None, max_length=64)
    metadata: dict[str, Any] | None = None


class SiteOut(BaseModel):
    id: UUID
    code: str
    site_key: str
    name: str
    site_type: str
    capacity_kw: float
    country: str
    region: str
    province: str
    district: str
    subdistrict: str
    lat: float | None
    lng: float | None
    timezone: str
    metadata: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class DeviceTypeCreate(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(default="INVERTER", max_length=32)
    description: str = Field(default="", max_length=500)
    allowed_commands: list[dict[str, Any]] = Field(default_factory=list)


class DeviceTypeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    category: str | None = Field(default=None, max_length=32)
    description: str | None = Field(default=None, max_length=500)
    allowed_commands: list[dict[str, Any]] | None = None


class DeviceTypeOut(BaseModel):
    id: UUID
    code: str
    name: str
    category: str
    description: str
    allowed_commands: list[dict[str, Any]]
    created_at: datetime
    updated_at: datetime


class DeviceCreate(BaseModel):
    site_id: UUID
    device_type_id: UUID
    device_key: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=160)
    mqtt_topic: str | None = Field(default=None, max_length=255)
    serial_number: str = Field(default="", max_length=120)
    firmware: str = Field(default="", max_length=64)
    is_enabled: bool = True
    metadata: dict[str, Any] = Field(default_factory=dict)


class DeviceUpdate(BaseModel):
    device_type_id: UUID | None = None
    name: str | None = Field(default=None, min_length=1, max_length=160)
    mqtt_topic: str | None = Field(default=None, max_length=255)
    serial_number: str | None = Field(default=None, max_length=120)
    firmware: str | None = Field(default=None, max_length=64)
    is_enabled: bool | None = None
    metadata: dict[str, Any] | None = None


class DeviceOut(BaseModel):
    id: UUID
    site_id: UUID
    device_type_id: UUID
    device_key: str
    name: str
    mqtt_topic: str
    serial_number: str
    firmware: str
    is_enabled: bool
    status: str
    last_seen_at: datetime | None
    metadata: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class MetricDefinitionCreate(BaseModel):
    device_type_id: UUID | None = None
    key: str = Field(min_length=1, max_length=64)
    column_name: str = Field(min_length=1, max_length=128, pattern=r"^[a-zA-Z_][a-zA-Z0-9_]*$")
    label: str = Field(min_length=1, max_length=120)
    unit: str = Field(default="", max_length=32)
    min_value: float | None = None
    max_value: float | None = None
    warn_threshold: float | None = None
    crit_threshold: float | None = None
    digits: int = Field(default=2, ge=0, le=6)


class MetricDefinitionUpdate(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=120)
    unit: str | None = Field(default=None, max_length=32)
    min_value: float | None = None
    max_value: float | None = None
    warn_threshold: float | None = None
    crit_threshold: float | None = None
    digits: int | None = Field(default=None, ge=0, le=6)


class MetricDefinitionOut(BaseModel):
    id: UUID
    device_type_id: UUID | None
    key: str
    column_name: str
    label: str
    unit: str
    min_value: float | None
    max_value: float | None
    warn_threshold: float | None
    crit_threshold: float | None
    digits: int
    created_at: datetime
