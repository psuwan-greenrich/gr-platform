from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration for dev-mgrdevices backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "GreenRich Devices Management"
    app_env: str = "development"
    tz: str = "Asia/Bangkok"
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:40115",
            "http://127.0.0.1:40115",
            "http://localhost:40100",
        ]
    )

    database_url: str = (
        "postgresql+asyncpg://pgadmin:pgP%40ssw0rd@iiot-postgres:5432/pgdb_grprjiiot"
    )
    telemetry_table: str = "mqtt_consumer"
    offline_threshold_seconds: int = 120

    # Auth via dev-users (with local fallback credentials)
    users_auth_url: str = "http://users-backend:8000"
    jwt_secret: str = "gr-mgrdevices-secret-2026-change-in-prod"
    jwt_ttl_seconds: int = 43200
    fallback_admin_username: str = "psuwan"
    fallback_admin_password: str = "@dmin4All"


@lru_cache
def get_settings() -> Settings:
    return Settings()
