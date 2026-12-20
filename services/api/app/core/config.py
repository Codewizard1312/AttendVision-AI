from __future__ import annotations

import secrets
from functools import lru_cache
from cryptography.fernet import Fernet
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "AttendVision AI"
    app_version: str = "0.1.0"
    api_prefix: str = "/api/v1"
    lightweight_mode: bool = True
    default_timezone: str = "Asia/Kolkata"
    log_level: str = "INFO"

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 7
    qr_signing_secret: str = ""
    biometric_encryption_key: str = ""
    challenge_ttl_seconds: int = 90
    idempotency_ttl_seconds: int = 600
    qr_rotation_seconds: int = 30

    database_url: str = "sqlite+aiosqlite:///./attendvision_dev.db"
    sync_database_url: str = "sqlite:///./attendvision_dev.db"
    redis_url: str = ""
    rate_limit_enabled: bool = True
    rate_limit_requests_per_minute: int = 120
    auth_rate_limit_per_minute: int = 20

    vision_service_url: str = "http://localhost:8001"
    vision_internal_api_key: str = ""
    vision_timeout_seconds: float = 10.0
    vision_match_threshold: float = 0.55
    vision_passive_liveness_threshold: float = 0.65

    allow_demo_seed: bool = False
    demo_user_password: str = ""

    sentry_dsn: str = ""
    otel_exporter_otlp_endpoint: str = ""
    otel_service_name: str = "attendvision-api"

    @field_validator("jwt_secret_key", mode="before")
    @classmethod
    def _ensure_jwt_secret(cls, v: str) -> str:
        if v and not v.startswith("REPLACE_"):
            return v
        # Safe ephemeral secret for local dev/testing only; production MUST supply env var.
        return secrets.token_urlsafe(48)

    @field_validator("qr_signing_secret", mode="before")
    @classmethod
    def _ensure_qr_secret(cls, v: str) -> str:
        if v and not v.startswith("REPLACE_"):
            return v
        return secrets.token_urlsafe(48)

    @field_validator("biometric_encryption_key", mode="before")
    @classmethod
    def _ensure_biometric_key(cls, v: str) -> str:
        if v and not v.startswith("REPLACE_"):
            return v
        return Fernet.generate_key().decode()

    @field_validator("vision_service_url", mode="before")
    @classmethod
    def _strip_vision_url(cls, v: str) -> str:
        return v.strip().rstrip("/") if isinstance(v, str) else v

    @field_validator("vision_internal_api_key", mode="before")
    @classmethod
    def _ensure_vision_key(cls, v: str) -> str:
        if v and not v.startswith("REPLACE_"):
            return v
        return secrets.token_urlsafe(32)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    def validate_production_secrets(self) -> None:
        if not self.is_production:
            return
        if self.allow_demo_seed:
            raise RuntimeError("ALLOW_DEMO_SEED must be false in production.")
        if self.database_url.startswith("sqlite"):
            raise RuntimeError("SQLite is not permitted in production.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
