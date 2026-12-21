"""Settings loaded from environment variables (and `.env` in development)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Gmail OAuth (see scripts/get_refresh_token.py)
    google_client_id: str = ""
    google_client_secret: str = ""
    google_refresh_token: str = ""
    # The company whose tickets come from this Gmail inbox.
    gmail_company_slug: str = "default"

    # Supabase Postgres, session pooler connection string (port 5432)
    database_url: str = ""

    # Anthropic, used by Pydantic AI
    anthropic_api_key: str = ""
    classifier_model: str = "anthropic:claude-haiku-5-5"
    agent_model: str = "anthropic:claude-sonnet-5-5"

    # Poller
    poll_interval_seconds: int = 60
    max_attempts: int = 3
    # When false the pipeline decides but never sends mail (safe first run).
    send_replies: bool = False

    # Fernet key that encrypts each company's Gmail refresh token in the database.
    token_encryption_key: str = ""

    # Dashboard accounts (created by the operator; there is no public sign-up)
    # Browsers only send Secure cookies over HTTPS (and http://localhost in most browsers).
    session_cookie_secure: bool = True
    session_days: int = 14
    max_login_failures: int = 10
    lockout_minutes: int = 15


@lru_cache
def get_settings() -> Settings:
    return Settings()
