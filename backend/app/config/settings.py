from functools import lru_cache
from typing import Annotated, List

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

_INSECURE_SECRET_PLACEHOLDERS = {
    "",
    "dev-only-insecure-secret-key-change-in-production",
    "replace_with_secure_random_value",
    "replace-with-secure-random-secret",
    "changeme",
    "secret",
}


def normalize_database_url(url: str) -> str:
    """Normalize standard postgres:// or postgresql:// URLs (e.g. Neon.tech) to postgresql+psycopg://."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "EasyBiz AI"
    APP_ENV: str = "development"
    APP_SECRET_KEY: str = "dev-only-insecure-secret-key-change-in-production"
    JWT_SECRET: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    DATABASE_URL: str = (
        "postgresql+psycopg://easybiz:easybiz_dev_password@localhost:5432/easybiz"
    )
    REDIS_URL: str = "redis://localhost:6379/0"

    CORS_ORIGINS: Annotated[List[str], NoDecode] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    LOG_LEVEL: str = "INFO"
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_AUTH_PER_MINUTE: int = 10
    RATE_LIMIT_AI_PER_MINUTE: int = 20

    AI_PROVIDER: str = "gemini"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    OPENAI_API_KEY: str = ""

    @model_validator(mode="after")
    def validate_security_settings(self) -> "Settings":
        # Prefer explicit JWT_SECRET if set, otherwise fall back to APP_SECRET_KEY
        if self.JWT_SECRET.strip():
            self.APP_SECRET_KEY = self.JWT_SECRET.strip()
        else:
            self.JWT_SECRET = self.APP_SECRET_KEY

        if self.APP_ENV.strip().lower() == "production":
            secret = self.APP_SECRET_KEY.strip()
            if secret.lower() in _INSECURE_SECRET_PLACEHOLDERS or len(secret) < 32:
                raise ValueError(
                    "JWT_SECRET / APP_SECRET_KEY must be a non-default secret of at least 32 characters in production."
                )
        return self

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def coerce_database_url(cls, v: object) -> str:
        if not isinstance(v, str) or not v.strip():
            return "postgresql+psycopg://easybiz:easybiz_dev_password@localhost:5432/easybiz"
        return normalize_database_url(v)

    @field_validator("GEMINI_MODEL", mode="before")
    @classmethod
    def normalize_gemini_model(cls, v: object) -> str:
        if not isinstance(v, str):
            return "gemini-3.5-flash-lite"
        cleaned = v.strip()
        if cleaned.lower().startswith("models/"):
            cleaned = cleaned[len("models/") :]
        return cleaned or "gemini-3.5-flash-lite"

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: object) -> List[str]:
        if isinstance(v, str):
            stripped = v.strip()
            if stripped.startswith("["):
                import json
                return [str(o).strip() for o in json.loads(stripped)]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        if isinstance(v, list):
            return v
        return ["http://localhost:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
