"""Environment-backed runtime configuration."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Bank Account Service (Unified Labs 1–10)"
    app_env: str = "development"
    database_url: str = "sqlite:///./data/bank_production.db"
    log_level: str = "INFO"
    nbu_rates_url: str = "https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange?json"
    external_api_timeout: float = 5.0


@lru_cache
def get_settings() -> Settings:
    return Settings()
