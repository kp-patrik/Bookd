from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = 'Bookd API'
    environment: Literal['development', 'production', 'test'] = 'development'
    debug: bool = Field(default=False)
    database_url: str = 'postgresql+psycopg://postgres:postgres@localhost:5432/bookd'
    redis_url: str = 'redis://localhost:6379/0'
    jwt_secret: str = 'change-me-in-production'
    access_token_minutes: int = 10
    jwt_issuer: str = 'bookd-api'
    jwt_audience: str = 'bookd-client'
    otp_allowed_countries: str = '+31,+40'
    otp_provider: Literal['console', 'sms'] = 'console'
    sms_account_sid: str | None = None
    sms_auth_token: str | None = None
    sms_from_number: str | None = None
    ai_enabled: bool = False
    ai_provider: Literal['fallback', 'openai-compatible'] = 'fallback'
    ai_api_key: str | None = None
    cache_ttl_seconds: int = 60
    cors_origins: str = 'http://localhost:5173,http://localhost:8081'
    sentry_dsn: str | None = None
    sentry_traces_sample_rate: float = 0.0
    feature_weekly_highlights: bool = False
    highlights_min_reviews: int = 3
    highlights_min_completed_bookings: int = 10
    highlights_prior_rating: float = 4.0
    highlights_prior_weight: int = 5
    highlights_weight_rating: float = 0.45
    highlights_weight_reviews: float = 0.15
    highlights_weight_recency: float = 0.10
    highlights_weight_bookings: float = 0.10
    highlights_weight_repeat: float = 0.10
    highlights_weight_reliability: float = 0.10
    payments_mode: Literal['platform', 'connect'] = 'platform'
    stripe_secret_key: str | None = None
    stripe_webhook_secret: str | None = None
    stripe_publishable_key: str | None = None
    stripe_api_version: str = '2024-12-18.acacia'
    crm_encryption_key: str | None = None

    model_config = SettingsConfigDict(env_file='.env', case_sensitive=False)

    def model_post_init(self, __context: object) -> None:
        if self.environment == 'production' and (len(self.jwt_secret) < 32 or self.jwt_secret == 'change-me-in-production'):
            raise ValueError('JWT_SECRET must be a unique value of at least 32 characters in production')


@lru_cache
def get_settings() -> Settings:
    return Settings()
