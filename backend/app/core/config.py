"""Application settings.

All configuration comes from environment variables (or a local ``.env``).
Defaults are chosen so the platform boots with zero external services:
SQLite for persistence and an in-memory cache instead of Redis.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "FinSight 360"
    environment: str = "development"  # development | test | production
    debug: bool = False

    # Persistence. PostgreSQL in Docker, SQLite for zero-dependency dev.
    database_url: str = "sqlite:///./finsight.db"

    # Cache / rate limiting. Empty string -> in-process fallback.
    redis_url: str = ""

    # Auth
    secret_key: str = "change-me-in-production"
    access_token_minutes: int = 30
    refresh_token_days: int = 14

    # Rate limiting (requests per window, per client)
    rate_limit_requests: int = 120
    rate_limit_window_seconds: int = 60

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Demo data
    seed_on_startup: bool = False

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
