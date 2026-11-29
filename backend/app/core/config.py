import secrets

from dotenv import load_dotenv
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()

_TEMPLATE_KEYS = {
    "saferoute-hackathon-24h-super-secret-key-2026",
    "change-this-in-production-to-a-secure-random-key",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    PROJECT_NAME: str = "SafeRoute AI Backend"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"

    RISK_POLICY_JSON: str | None = None
    ENABLE_DEMO_ACCOUNTS: bool = False
    PERSISTENT_UPLOADS: bool = False

    # Zero-cost policy: no paid API keys. Routing uses free OSRM (see AGENTS.md).

    # Database
    DATABASE_URL: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/saferoute"

    # Security & JWT. No built-in key: production refuses to start without one, and
    # development gets a random per-process key (tokens end when the process restarts).
    SECRET_KEY: str = ""
    SECRET_KEY_EPHEMERAL: bool = False
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    # CORS. The Android app is not a browser and needs none. Only if a browser client is
    # added, list its origins, comma-separated: BACKEND_CORS_ORIGINS=http://localhost:5173
    BACKEND_CORS_ORIGINS: str = ""

    # In-process request limits (single worker; see app/core/rate_limit.py).
    RATE_LIMIT_ENABLED: bool = True

    # Uploads
    UPLOAD_DIR: str = "uploads"
    MAX_IMAGE_SIZE_MB: int = 5
    ALLOWED_IMAGE_TYPES: list[str] = ["image/jpeg", "image/png", "image/webp"]

    @property
    def cors_origins(self) -> list[str]:
        return [v.strip() for v in self.BACKEND_CORS_ORIGINS.split(",") if v.strip()]

    @model_validator(mode="after")
    def ephemeral_development_key(self):
        if not self.SECRET_KEY and self.ENVIRONMENT.lower() != "production":
            self.SECRET_KEY = secrets.token_hex(32)
            self.SECRET_KEY_EPHEMERAL = True
        return self

    def validate_production_security(self):
        """Production must not start with weak or shared settings."""
        if self.ENVIRONMENT.lower() == "production":
            if not self.PERSISTENT_UPLOADS:
                raise ValueError("Production requires persistent private photo storage")
            if len(self.SECRET_KEY) < 32 or self.SECRET_KEY in _TEMPLATE_KEYS:
                raise ValueError("Production requires SECRET_KEY: at least 32 random characters, not a template value")
            if "*" in self.cors_origins:
                raise ValueError("Production must not allow every CORS origin")


settings = Settings()
settings.validate_production_security()
