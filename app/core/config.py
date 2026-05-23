from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    llm_provider: str = Field(default="openai", validation_alias="LLM_PROVIDER")
    llm_model: str = Field(default="openai:gpt-5-mini", validation_alias="LLM_MODEL")
    openai_api_key: str | None = Field(default=None, validation_alias="OPENAI_API_KEY")
    google_api_key: str | None = Field(default=None, validation_alias="GOOGLE_API_KEY")
    payment_api_base_url: str = Field(
        default="https://se-payment-verification-api.service.external.usea2.aws.prodigaltech.com",
        validation_alias="PAYMENT_API_BASE_URL",
    )
    max_verification_attempts: int = Field(default=3, validation_alias="MAX_VERIFICATION_ATTEMPTS")
    max_payment_attempts: int = Field(default=3, validation_alias="MAX_PAYMENT_ATTEMPTS")
    log_level: str = Field(default="INFO", validation_alias="LOG_LEVEL")

@lru_cache
def get_settings() -> Settings:
    return Settings()
