"""Application configuration via pydantic-settings.

All values are read from environment variables (or a local .env file). See
.env.example for the full list and documentation.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- Devin API ---
    devin_api_key: str = ""
    devin_org_id: str = ""
    devin_create_as_user_id: str | None = None
    devin_api_base: str = "https://api.devin.ai/v3"
    devin_app_base: str = "https://app.devin.ai"
    devin_playbook_id: str | None = None
    # Optional cap so a runaway session can't burn unlimited credits.
    devin_max_acu_limit: int | None = None

    @field_validator("devin_max_acu_limit", mode="before")
    @classmethod
    def _empty_str_to_none(cls, v: object) -> object:
        if v == "":
            return None
        return v

    # --- GitHub ---
    github_token: str = ""
    github_api_base: str = "https://api.github.com"
    github_webhook_secret: str = ""

    # --- Storage ---
    database_url: str = "sqlite:///./autopilot.db"

    # --- Behavior ---
    target_repo_full_name: str = ""
    required_label: str = "devin-ready"
    # When true (or when no Devin API key is configured) the app simulates
    # session creation instead of calling the real Devin API. This keeps the
    # full pipeline runnable for demos and tests with zero credit usage.
    dry_run: bool = False

    @property
    def devin_configured(self) -> bool:
        return bool(self.devin_api_key and self.devin_org_id)

    @property
    def github_configured(self) -> bool:
        return bool(self.github_token)

    @property
    def effective_dry_run(self) -> bool:
        """Simulate when explicitly requested or when Devin creds are missing."""
        return self.dry_run or not self.devin_configured


@lru_cache
def get_settings() -> Settings:
    return Settings()
