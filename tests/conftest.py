import os
from pathlib import Path

import psycopg
import pytest

from app.config import get_settings

MIGRATIONS = sorted((Path(__file__).parents[1] / "supabase" / "migrations").glob("*.sql"))


@pytest.fixture(autouse=True)
def _settings(monkeypatch):
    """Isolate tests from a developer's .env."""
    for key in ("SEND_REPLIES", "ALLOW_SIGNUP", "GMAIL_COMPANY_SLUG", "SESSION_COOKIE_SECURE"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setenv("DATABASE_URL", "postgresql://unused.invalid/none")
    monkeypatch.chdir(Path(__file__).parent)  # no .env here
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def pg(monkeypatch):
    """A fresh, migrated database. Skipped unless TEST_DATABASE_URL is set.

    Never point TEST_DATABASE_URL at a real database: every test wipes it.
    """
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set")
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("drop schema public cascade; create schema public;")
        for path in MIGRATIONS:
            conn.execute(path.read_text())
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    return url
