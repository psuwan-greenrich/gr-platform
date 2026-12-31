from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    db_schema: str = "cam4g"
    mediamtx_api_url: str = "http://mediamtx:9997"
    mediamtx_hls_url: str = "http://mediamtx:8888"
    mediamtx_user: str = "surv-backend"
    mediamtx_password: str = Field(min_length=12)

    public_host: str = "localhost"
    rtsp_port: int = 8554
    rtmp_port: int = 1935
    srt_port: int = 8890

    admin_user: str = "admin"
    admin_password: str = Field(min_length=10)
    session_secret: str = Field(min_length=32)
    cookie_secure: bool = False

    enable_stream_auth_webhook: bool = False
    webhook_secret: str = Field(min_length=16)

    recordings_dir: str = "/recordings"
    recordings_tz: str = "UTC"

    default_record_mode: str = "duration"
    default_duration: str = "15m"
    default_size: str = "500MB"
    default_retention_days: int = 7
    size_apply_while_online: bool = False

    retention_enabled: bool = False
    emergency_delete_enabled: bool = False
    min_keep_hours: int = 24
    disk_warn_percent: float = 80
    disk_critical_percent: float = 90

    poll_seconds: int = 5
    scan_seconds: int = 30

    notify_enabled: bool = True
    notify_url: str = ""
    notify_api_key: str = ""
    notify_send_recovery: bool = True
    notify_timeout_seconds: float = 5.0

    # Central RBAC user management (dev-users)
    users_auth_url: str = ""
    users_auth_timeout_seconds: float = 3.0


settings = Settings()
