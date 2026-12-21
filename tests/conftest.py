import os
from pathlib import Path

import psycopg
import pytest

from app.config import get_settings

MIGRATIONS = sorted((Path(__file__).parents[1] / "supabase" / "migrations").glob("*.sql"))


@pytest.fixture(autouse=True)
def _settings(monkeypatch):
    """Isolate tests from a developer's .env."""
    for key in ("SEND_REPLIES", "GMAIL_COMPANY_SLUG", "SESSION_COOKIE_SECURE", "TOKEN_ENCRYPTION_KEY",
                "GOOGLE_REFRESH_TOKEN", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"):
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


def make_company(name: str, owner_email: str, password: str = "correct-horse-1", onboarded: bool = True,
                 category: str = "online-store"):
    """Provision a company like scripts.setup_company does, then sign its owner in.

    The owner's password is set to `password` with the change-password flag cleared, unless
    password is None: then the temporary password is kept and returned on the client as `.temp_password`.
    """
    from fastapi.testclient import TestClient

    from app import auth, db, main, provisioning

    domain = owner_email.split("@")[1]
    company, temp = provisioning.create_company_with_owner(name, category, f"support@{domain}", owner_email)
    if onboarded:
        db.mark_onboarded(company.id)
    if password is None:
        password = temp
    else:
        user = db.get_user_by_email(owner_email)
        db.set_password(user["id"], auth.hash_password(password))
    client = TestClient(main.app)
    r = client.post("/api/auth/login", json={"email": owner_email, "password": password})
    assert r.status_code == 200, r.text
    client.temp_password = temp
    client.company = company
    return client
