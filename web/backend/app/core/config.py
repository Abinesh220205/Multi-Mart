"""Application settings, loaded from environment variables / .env (never hard-code secrets)."""
from __future__ import annotations

import base64
import hashlib
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    ENV: str = "development"  # development | test | production
    PROJECT_NAME: str = "MultiMart"
    API_V1_PREFIX: str = "/api/v1"

    # Required: no defaults so secrets can never silently fall back to source code values.
    DATABASE_URL: str
    SECRET_KEY: str
    REDIS_URL: str = ""
    ENCRYPTION_KEY: str = ""  # Fernet key for tenant payment secrets; derived from SECRET_KEY if empty

    JWT_ISSUER: str = "commerce-platform"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14
    EMAIL_TOKEN_EXPIRE_HOURS: int = 24
    PASSWORD_RESET_EXPIRE_MINUTES: int = 60
    BCRYPT_ROUNDS: int = 12

    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:8080"
    BASE_DOMAIN: str = "localhost"  # storefront subdomains: <slug>.BASE_DOMAIN
    EXTRA_PLATFORM_HOSTS: str = ""  # comma separated hosts that are NOT tenant custom domains
    FRONTEND_URL: str = "http://localhost:8080"
    TRUST_PROXY_HEADERS: bool = False

    AUTO_APPROVE_TENANTS: bool = False
    DEFAULT_PLAN_CODE: str = "starter"
    TRIAL_DAYS: int = 14
    PENDING_ORDER_TTL_MINUTES: int = 30
    ENABLE_BACKGROUND_JOBS: bool = True

    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_PER_MINUTE: int = 300
    AUTH_RATE_LIMIT_PER_MINUTE: int = 20

    # Razorpay (test mode keys). Without keys the in-process mock gateway is used (non-production only).
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_WEBHOOK_SECRET: str = ""
    RAZORPAY_MOCK: bool = False

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    EMAIL_FROM: str = "no-reply@platform.local"

    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_MB: int = 8

    SUPERADMIN_EMAIL: str = ""
    SUPERADMIN_PASSWORD: str = ""

    @property
    def is_production(self) -> bool:
        return self.ENV == "production"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def platform_hosts(self) -> set[str]:
        hosts = {self.BASE_DOMAIN, "localhost", "127.0.0.1", "testserver", "backend", "nginx", "app"}
        hosts.update(h.strip().lower() for h in self.EXTRA_PLATFORM_HOSTS.split(",") if h.strip())
        return hosts

    @property
    def fernet_key(self) -> bytes:
        if self.ENCRYPTION_KEY:
            return self.ENCRYPTION_KEY.encode()
        return base64.urlsafe_b64encode(hashlib.sha256(self.SECRET_KEY.encode()).digest())

    def validate_for_runtime(self) -> None:
        if self.is_production:
            if len(self.SECRET_KEY) < 32 or self.SECRET_KEY.lower().startswith("change"):
                raise RuntimeError("SECRET_KEY must be a random value of at least 32 characters in production")
            if self.RAZORPAY_MOCK:
                raise RuntimeError("RAZORPAY_MOCK must be disabled in production")


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


settings = get_settings()
