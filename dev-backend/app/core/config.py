from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "GreenRich Platform API"
    app_env: str = "development"
    log_level: str = "INFO"
    tz: str = "Asia/Bangkok"
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:40100", "http://127.0.0.1:40100"]
    )

    # PostgreSQL + TimescaleDB
    database_url: str = (
        "postgresql+asyncpg://pgadmin:pgP%40ssw0rd@iiot-postgres:5432/pgdb_grprjiiot"
    )
    telemetry_table: str = "mqtt_consumer"
    offline_threshold_seconds: int = 120

    # Mosquitto MQTT
    mqtt_host: str = "mosquitto"
    mqtt_port: int = 1883
    mqtt_username: str = ""
    mqtt_password: str = ""

    # MediaMTX
    mediamtx_api_url: str = "http://mediamtx:9997"
    mediamtx_hls_url: str = "http://mediamtx:8888"
    mediamtx_webrtc_url: str = "http://mediamtx:8889"
    mediamtx_rtsp_url: str = "rtsp://mediamtx:8554"

    # Existing Services
    netcam_url: str = "http://surv-backend:8000"
    netcam_username: str = "admin"
    netcam_password: str = ""

    notify_url: str = "http://dev-notify:4200"
    notify_api_key: str = ""

    upimage_url: str = "http://cam-ftp-viewer:8000"
    users_url: str = ""

    # Security / JWT
    jwt_algorithm: str = "EdDSA"
    jwt_key_id: str = "gr-key-1"
    jwt_access_ttl_seconds: int = 900
    jwt_refresh_ttl_days: int = 30
    jwt_private_key_pem: str = ""
    jwt_public_key_pem: str = ""
    cookie_secure: bool = False


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
