"""Configuration settings for TriageFlow API."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings validated from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "TriageFlow Decision-Support API"
    ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # Security
    JWT_SECRET_KEY: str = "insecure-dev-secret-key-change-in-production-1234567890"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # PII Encryption Key (AES-128-CBC + HMAC-SHA256 via Fernet, 32 url-safe base64-encoded bytes)
    FERNET_KEY: str = "uXl_R7PZk8Q9wKz0bNvJ3T5uXl_R7PZk8Q9wKz0bNvI="

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./triageflow.db"

    # Redis & ARQ Job Queue
    REDIS_URL: str = "redis://localhost:6379/0"

    # AI & Pipeline Settings
    GROQ_API_KEY: str | None = None
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    TRIAGE_MODE: str = "hybrid"  # 'hybrid' | 'rules' | 'llm'
    DEGRADED_MODE: bool = False

    # CORS
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
    ]


settings = Settings()
