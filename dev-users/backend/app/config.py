from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration for dev-users backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "GreenRich User & RBAC Management"
    app_env: str = "development"
    tz: str = "Asia/Bangkok"
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:40114",
            "http://127.0.0.1:40114",
            "http://localhost:40100",
        ]
    )

    database_url: str = (
        "postgresql+asyncpg://pgadmin:pgP%40ssw0rd@iiot-postgres:5432/pgdb_grprjiiot"
    )
    jwt_secret: str = "change-me-in-production-32-chars-min"
    jwt_ttl_seconds: int = 43200
    bootstrap_admin_username: str = "psuwan"
    bootstrap_admin_email: str = "psuwan@greenrich.co.th"
    bootstrap_admin_password: str = "@dmin4All"


@lru_cache
def get_settings() -> Settings:
    return Settings()
