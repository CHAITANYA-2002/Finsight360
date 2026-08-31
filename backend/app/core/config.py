"""Application settings.

All configuration comes from environment variables (or a local ``.env``).
Defaults are chosen so the platform boots with zero external services:
SQLite for persistence and an in-memory cache instead of Redis.
"""

from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PLACEHOLDER_SECRET_KEY = "change-me-in-production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "FinSight 360"
    environment: str = "development"  # development | test | production
    debug: bool = False

    # Persistence. PostgreSQL in Docker, SQLite for zero-dependency dev.
    database_url: str = "sqlite:///./finsight.db"

    # Cache / rate limiting. Empty string -> in-process fallback.
    redis_url: str = ""

    # Auth. The placeholder below is deliberately obvious and is refused in
    # production by _reject_placeholder_secret_in_production, because a JWT
    # signing key that ships in a public repository lets anyone mint a token
    # for any account.
    secret_key: str = PLACEHOLDER_SECRET_KEY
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

    @model_validator(mode="after")
    def _reject_placeholder_secret_in_production(self) -> "Settings":
        """
        Refuse to boot a production deployment on the shipped signing key.

        Docker Compose already fails fast when SECRET_KEY is unset, but nothing
        stopped a bare `ENVIRONMENT=production uvicorn app.main:app` from running
        on the default. Since that default is public, every token it signs is
        forgeable, so this is a startup error rather than a warning.
        """
        if self.is_production and self.secret_key == PLACEHOLDER_SECRET_KEY:
            raise ValueError(
                "SECRET_KEY is still the placeholder value while ENVIRONMENT=production. "
                "Set it to a long random string, e.g. `openssl rand -hex 32`."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
