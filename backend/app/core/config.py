"""Centralized Pydantic BaseSettings configuration for MilkShield backend."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded strictly from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: str = Field(default="development", alias="ENVIRONMENT")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    use_mock_services: bool = Field(default=True, alias="USE_MOCK_SERVICES")

    database_url: str = Field(
        default="postgresql+asyncpg://milkshield:milkshield_dev_password_change_me@localhost:5432/milkshield_db",
        alias="DATABASE_URL",
    )
    sync_database_url: str = Field(
        default="postgresql+psycopg://milkshield:milkshield_dev_password_change_me@localhost:5432/milkshield_db",
        alias="SYNC_DATABASE_URL",
    )

    cors_origins: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000",
        alias="CORS_ORIGINS",
    )

    jwt_secret_key: str = Field(
        default="dev_only_insecure_placeholder_override_in_env",
        alias="JWT_SECRET_KEY",
    )
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(default=30, alias="ACCESS_TOKEN_EXPIRE_MINUTES")
    refresh_token_expire_days: int = Field(default=7, alias="REFRESH_TOKEN_EXPIRE_DAYS")
    google_client_id: str = Field(default="", alias="GOOGLE_CLIENT_ID")

    ed25519_private_key_b64: str = Field(default="", alias="MILKSHIELD_ED25519_PRIVATE_KEY_B64")
    ed25519_public_key_b64: str = Field(default="", alias="MILKSHIELD_ED25519_PUBLIC_KEY_B64")
    # Directory holding the served YOLO model + manifest.json (shared with the Farmer PWA).
    # Empty = <repo>/frontend/public/models when running from a source checkout.
    vision_model_dir: str = Field(default="", alias="VISION_MODEL_DIR")

    open_meteo_archive_url: str = Field(
        default="https://archive-api.open-meteo.com/v1/archive",
        alias="OPEN_METEO_ARCHIVE_URL",
    )
    open_meteo_forecast_url: str = Field(
        default="https://api.open-meteo.com/v1/forecast",
        alias="OPEN_METEO_FORECAST_URL",
    )
    open_meteo_timeout_seconds: float = Field(default=5.0, alias="OPEN_METEO_TIMEOUT_SECONDS")
    weather_cache_ttl_seconds: int = Field(default=21600, alias="WEATHER_CACHE_TTL_SECONDS")

    scan_rate_limit_device_per_minute: int = Field(
        default=10, alias="SCAN_RATE_LIMIT_DEVICE_PER_MINUTE"
    )
    scan_rate_limit_ip_per_minute: int = Field(
        default=60, alias="SCAN_RATE_LIMIT_IP_PER_MINUTE"
    )
    scan_rate_limit_window_seconds: int = Field(
        default=60, alias="SCAN_RATE_LIMIT_WINDOW_SECONDS"
    )
    dev_seed_password: str = Field(
        default="MilkShield!Dev2026", alias="DEV_SEED_PASSWORD"
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
