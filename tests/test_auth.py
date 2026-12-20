"""Sign-up, login, lockout and sessions, against a real Postgres (TEST_DATABASE_URL)."""

import pytest
from fastapi.testclient import TestClient

from app import auth, db, main
from app.config import get_settings

GOOD = {"company_name": "Acme Kites", "email": "Owner@Acme.test", "password": "correct-horse-1"}


@pytest.fixture
def client(pg, monkeypatch):
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")  # TestClient talks plain http
    get_settings.cache_clear()
    return TestClient(main.app)


def test_register_creates_company_owner_and_session(client):
    r = client.post("/api/auth/register", json=GOOD)
    assert r.status_code == 201
    assert r.json()["company"]["name"] == "Acme Kites" and r.json()["company"]["slug"] == "acme-kites"
    me = client.get("/api/auth/me").json()
    assert me["email"] == "owner@acme.test"  # stored lowercase


def test_session_cookie_flags(pg, monkeypatch):
    r = TestClient(main.app).post("/api/auth/register", json=GOOD)
    cookie = r.headers["set-cookie"]
    assert "HttpOnly" in cookie and "Secure" in cookie and "SameSite=lax" in cookie


def test_only_a_hash_of_the_token_is_stored(client):
    client.post("/api/auth/register", json=GOOD)
    token = client.cookies["session"]
    assert db.get_session_user(auth.token_hash(token)) is not None
    assert db.get_session_user(token) is None


def test_register_rejects_duplicate_email_short_password_and_bad_email(client):
    assert client.post("/api/auth/register", json=GOOD).status_code == 201
    assert client.post("/api/auth/register", json={**GOOD, "email": "OWNER@acme.test"}).status_code == 409
    short = {**GOOD, "email": "x@y.test", "password": "short"}
    assert client.post("/api/auth/register", json=short).status_code == 422
    assert client.post("/api/auth/register", json={**GOOD, "email": "not-an-email"}).status_code == 422


def test_same_company_name_gets_a_new_slug(client):
    client.post("/api/auth/register", json=GOOD)
    r = client.post("/api/auth/register", json={**GOOD, "email": "other@acme.test"})
    assert r.json()["company"]["slug"] == "acme-kites-2"


def test_company_named_default_cannot_take_the_inbox_slug(client):
    r = client.post("/api/auth/register", json={**GOOD, "company_name": "Default"})
    assert r.json()["company"]["slug"] == "default-2"


def test_signup_can_be_closed(client, monkeypatch):
    monkeypatch.setenv("ALLOW_SIGNUP", "false")
    get_settings.cache_clear()
    assert client.post("/api/auth/register", json=GOOD).status_code == 403


def test_login_logout(client):
    client.post("/api/auth/register", json=GOOD)
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401
    r = client.post("/api/auth/login", json={"email": "owner@acme.test", "password": GOOD["password"]})
    assert r.status_code == 200 and client.get("/api/auth/me").status_code == 200


def test_wrong_password_and_unknown_email_look_the_same(client):
    client.post("/api/auth/register", json=GOOD)
    client.cookies.clear()
    a = client.post("/api/auth/login", json={"email": "owner@acme.test", "password": "wrong-password"})
    b = client.post("/api/auth/login", json={"email": "nobody@acme.test", "password": "wrong-password"})
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_account_locks_after_repeated_failures(client, monkeypatch):
    monkeypatch.setenv("MAX_LOGIN_FAILURES", "3")
    get_settings.cache_clear()
    client.post("/api/auth/register", json=GOOD)
    client.cookies.clear()
    for _ in range(3):
        client.post("/api/auth/login", json={"email": GOOD["email"], "password": "wrong-password"})
    right = client.post("/api/auth/login", json={"email": GOOD["email"], "password": GOOD["password"]})
    assert right.status_code == 401


def test_expired_session_is_rejected(client, pg):
    import psycopg

    client.post("/api/auth/register", json=GOOD)
    with psycopg.connect(pg, autocommit=True) as conn:
        conn.execute("update sessions set expires_at = now() - interval '1 minute'")
    assert client.get("/api/auth/me").status_code == 401
