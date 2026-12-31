"""Application settings loaded from environment variables."""
from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[3] / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    environment: str = "development"
    app_name: str = "OPSPILOT"
    app_version: str = "1.0.0"
    debug: bool = False

    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    log_level: str = "INFO"

    database_url: str = "sqlite:///./opspilot.db"
    redis_url: str = ""

    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    password_reset_token_expire_minutes: int = 30

    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://tauri.localhost,https://tauri.localhost,tauri://localhost"
    )

    max_upload_size_mb: int = 10
    upload_dir: str = "./uploads"
    backup_dir: str = "./backups"
    allowed_upload_extensions: str = (
        ".pdf,.png,.jpg,.jpeg,.gif,.txt,.csv,.log,.xlsx,.docx,.json"
    )

    rate_limit_requests_per_minute: int = 120
    auth_rate_limit_per_minute: int = 20

    seed_demo_data: bool = True
    demo_admin_email: str = "admin@opspilot.io"
    demo_admin_password: str = "OpsPilot@2026!"

    monitoring_agent_token: str = ""

    @field_validator("jwt_secret_key", mode="before")
    @classmethod
    def ensure_secret(cls, v: str) -> str:
        if not v or v.startswith("CHANGE_ME"):
            return secrets.token_urlsafe(48)
        return v

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def allowed_extensions_set(self) -> set[str]:
        return {
            ext.strip().lower()
            for ext in self.allowed_upload_extensions.split(",")
            if ext.strip()
        }

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache()
def get_settings() -> Settings:
    settings = Settings()
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.backup_dir).mkdir(parents=True, exist_ok=True)
    return settings
