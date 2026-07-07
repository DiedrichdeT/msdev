"""Centrale configuratie via environment variabelen (.env lokaal, Key Vault in Azure)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+psycopg://trader:trader@localhost:5432/trading"

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-opus-4-8"

    broker_backend: str = "sim"  # "sim" | "ibkr"
    ibkr_host: str = "127.0.0.1"
    ibkr_port: int = 4002
    ibkr_client_id: int = 17

    # Zie broker/safety.py: "paper" is de default en het MVP ondersteunt niets anders
    # zonder twee onafhankelijke, bewuste config-wijzigingen.
    trading_mode: str = "paper"
    live_trading_ack: str = ""

    starting_cash: float = 100_000.0
    base_currency: str = "EUR"

    # Risk-limieten. Deterministisch afgedwongen in risk/engine.py; het LLM kan ze
    # niet overschrijven. Leverage/short is nooit toegestaan en niet configureerbaar.
    risk_max_position_pct: float = 0.12
    risk_max_sector_pct: float = 0.30

    watchlist_path: str = "app/watchlist.yaml"


@lru_cache
def get_settings() -> Settings:
    return Settings()
