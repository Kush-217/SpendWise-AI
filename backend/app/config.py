"""Application settings loaded from environment variables."""

from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
DEFAULT_DATA_DIR = BACKEND_DIR / "data"


class Settings(BaseSettings):
    """Runtime configuration with secure defaults."""

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "SpendWise AI"
    app_env: str = "development"
    debug: bool = False
    api_prefix: str = "/api/v1"

    # Security: if unset in development, generate a process-local random secret
    # (never embed a static hardcoded secret in source code).
    # In production (APP_ENV=production), SECRET_KEY must be explicitly set (>= 32 chars).
    secret_key: str = Field(default="")
    access_token_expire_minutes: int = 1440
    jwt_algorithm: str = "HS256"
    trust_proxy_headers: bool = False

    # Database: SQLite by default for local dev; PostgreSQL URL supported directly
    database_url: str = Field(
        default_factory=lambda: f"sqlite:///{(DEFAULT_DATA_DIR / 'spendwise.db').as_posix()}"
    )

    # CORS origins (comma-separated string or JSON list)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # File upload limits
    max_upload_mb: int = 10
    max_csv_rows: int = 25000
    pending_imports_dir: str = ""

    # Rate limits (requests per minute per client IP)
    rate_limit_auth_per_min: int = 30
    rate_limit_upload_per_min: int = 20
    rate_limit_api_per_min: int = 240

    # Google Gemini AI (optional)
    # Note: gemini-2.5-flash was deprecated in late 2026 and auto-routes to gemini-3.5-flash-lite.
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    # Default currency
    default_currency: str = "INR"

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        if not value:
            return f"sqlite:///{(DEFAULT_DATA_DIR / 'spendwise.db').as_posix()}"
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql+psycopg://", 1)
        if value.startswith("sqlite:///./"):
            rel = value[len("sqlite:///./") :]
            return f"sqlite:///{(BACKEND_DIR / rel).as_posix()}"
        return value

    def model_post_init(self, __context) -> None:
        raw_secret = (self.secret_key or "").strip()
        is_placeholder = "change-me" in raw_secret.lower()
        if self.app_env.lower() == "production":
            if not raw_secret or is_placeholder or len(raw_secret) < 32:
                raise RuntimeError(
                    "SECRET_KEY must be set to a strong random value (at least 32 characters) in production."
                )
        elif not raw_secret or is_placeholder:
            object.__setattr__(self, "secret_key", secrets.token_urlsafe(48))

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        return origins or ["http://localhost:5173", "http://127.0.0.1:5173"]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def pending_dir_path(self) -> Path:
        if self.pending_imports_dir and self.pending_imports_dir.strip():
            return Path(self.pending_imports_dir.strip())
        return DEFAULT_DATA_DIR / "pending_imports"

    @property
    def is_gemini_configured(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    def ensure_local_dirs(self) -> None:
        if self.database_url.startswith("sqlite:///"):
            db_path = Path(self.database_url[len("sqlite:///") :])
            db_path.parent.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_local_dirs()
    return settings
