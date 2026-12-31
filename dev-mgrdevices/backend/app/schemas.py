from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=256)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class MeOut(BaseModel):
    username: str
    is_superuser: bool
    user_type: str


class ProjectCreate(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    site_key: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=160)
    site_type: str = Field(default="AGRO_PV", max_length=32)
    capacity_kw: float = Field(default=0.0, ge=0.0)
    province: str = Field(default="", max_length=64)


class ProjectOut(BaseModel):
    id: UUID
    code: str
    site_key: str
    name: str
    site_type: str
    capacity_kw: float
    province: str
    device_count: int
    created_at: datetime


class DeviceTypeCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9_]+$")
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=32)
    description: str = Field(default="", max_length=500)


class DeviceTypeOut(BaseModel):
    id: UUID
    code: str
    name: str
    category: str
    description: str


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
    site_key: str
    site_name: str
    device_type_id: UUID
    device_type_code: str
    device_type_name: str
    category: str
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


class DiscoveredDeviceOut(BaseModel):
    mqtt_topic: str
    suggested_site_key: str
    suggested_device_key: str
    existing_site_id: UUID | None
    existing_site_name: str | None
    host: str | None
    message_count: int
    last_seen_at: datetime
    suggested_type_code: str
    sample_pv_power: float | None = None
    sample_inverter_temp: float | None = None


class ScanRegisterItem(BaseModel):
    mqtt_topic: str = Field(min_length=1, max_length=255)
    site_id: UUID | None = None
    site_key: str | None = Field(default=None, max_length=64)
    site_name: str | None = Field(default=None, max_length=160)
    device_type_id: UUID
    device_key: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=160)
    serial_number: str = Field(default="", max_length=120)
    firmware: str = Field(default="MQTT/Telegraf", max_length=64)
    auto_create_site: bool = True


class ScanRegisterResponse(BaseModel):
    registered_count: int
    devices: list[DeviceOut]
