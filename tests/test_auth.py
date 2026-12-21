"""Provisioning, login, lockout, sessions and password changes (real Postgres, TEST_DATABASE_URL)."""

import pytest
from fastapi.testclient import TestClient

from app import auth, db, main, provisioning
from app.config import get_settings
from tests.conftest import make_company

PASSWORD = "correct-horse-1"


@pytest.fixture
def client(pg, monkeypatch):
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")  # TestClient talks plain http
    get_settings.cache_clear()
    return make_company("Acme Kites", "Owner@Acme.test")


def test_register_is_gone(pg):
    r = TestClient(main.app).post("/api/auth/register",
                                  json={"company_name": "X", "email": "x@x.test", "password": PASSWORD})
    assert r.status_code in (404, 405)


def test_provisioning_creates_company_and_owner(client):
    me = client.get("/api/auth/me").json()
    assert me["email"] == "owner@acme.test"  # stored lowercase
    assert me["company"]["slug"] == "acme-kites" and me["company"]["category"] == "online-store"
    assert me["company"]["support_email"] == "support@acme.test"


def test_provisioning_slugs(pg):
    a, _ = provisioning.create_company_with_owner("Acme Kites", "other", "s@a.test", "a@a.test")
    b, _ = provisioning.create_company_with_owner("Acme Kites", "other", "s@b.test", "b@b.test")
    c, _ = provisioning.create_company_with_owner("Default", "other", "s@c.test", "c@c.test")
    assert (a.slug, b.slug, c.slug) == ("acme-kites", "acme-kites-2", "default-2")


@pytest.mark.parametrize(
    "args, message",
    [
        (("Acme", "boats", "s@a.test", "o@a.test"), "category"),
        (("Acme", "other", "not-an-email", "o@a.test"), "support email"),
        (("Acme", "other", "s@a.test", "nope"), "owner email"),
        (("A", "other", "s@a.test", "o@a.test"), "name"),
    ],
)
def test_provisioning_rejects_bad_input(pg, args, message):
    with pytest.raises(ValueError, match=message):
        provisioning.create_company_with_owner(*args)


def test_provisioning_rejects_taken_owner_email(pg):
    provisioning.create_company_with_owner("Acme", "other", "s@a.test", "o@a.test")
    with pytest.raises(ValueError, match="already"):
        provisioning.create_company_with_owner("Bolt", "other", "s@b.test", "O@a.test")


def test_session_cookie_flags(pg):
    provisioning.create_company_with_owner("Acme", "other", "s@a.test", "o@a.test")
    user = db.get_user_by_email("o@a.test")
    db.set_password(user["id"], auth.hash_password(PASSWORD))
    r = TestClient(main.app).post("/api/auth/login", json={"email": "o@a.test", "password": PASSWORD})
    cookie = r.headers["set-cookie"]
    assert "HttpOnly" in cookie and "Secure" in cookie and "SameSite=lax" in cookie


def test_only_a_hash_of_the_token_is_stored(client):
    token = client.cookies["session"]
    assert db.get_session_user(auth.token_hash(token)) is not None
    assert db.get_session_user(token) is None


def test_login_logout(client):
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401
    r = client.post("/api/auth/login", json={"email": "owner@acme.test", "password": PASSWORD})
    assert r.status_code == 200 and client.get("/api/auth/me").status_code == 200


def test_wrong_password_and_unknown_email_look_the_same(client):
    client.cookies.clear()
    a = client.post("/api/auth/login", json={"email": "owner@acme.test", "password": "wrong-password"})
    b = client.post("/api/auth/login", json={"email": "nobody@acme.test", "password": "wrong-password"})
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_account_locks_after_repeated_failures(client, monkeypatch):
    monkeypatch.setenv("MAX_LOGIN_FAILURES", "3")
    get_settings.cache_clear()
    client.cookies.clear()
    for _ in range(3):
        client.post("/api/auth/login", json={"email": "owner@acme.test", "password": "wrong-password"})
    right = client.post("/api/auth/login", json={"email": "owner@acme.test", "password": PASSWORD})
    assert right.status_code == 401


def test_expired_session_is_rejected(client, pg):
    import psycopg

    with psycopg.connect(pg, autocommit=True) as conn:
        conn.execute("update sessions set expires_at = now() - interval '1 minute'")
    assert client.get("/api/auth/me").status_code == 401


# ------------------------------------------------------------- passwords


@pytest.fixture
def fresh_owner(pg, monkeypatch):
    """Owner signed in with the temporary password from setup."""
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    get_settings.cache_clear()
    return make_company("Kitecraft", "owner@kc.test", password=None, onboarded=False)


def test_provisioned_owner_must_change_password(fresh_owner):
    assert fresh_owner.get("/api/auth/me").json()["must_change_password"] is True
    r = fresh_owner.post("/api/auth/password", json={"new_password": "a-new-password-1"})
    assert r.status_code == 200
    assert fresh_owner.get("/api/auth/me").json()["must_change_password"] is False

    other = TestClient(main.app)
    temp = fresh_owner.temp_password
    old = other.post("/api/auth/login", json={"email": "owner@kc.test", "password": temp})
    assert old.status_code == 401
    new = other.post("/api/auth/login", json={"email": "owner@kc.test", "password": "a-new-password-1"})
    assert new.status_code == 200


def test_password_change_requires_current_when_not_forced(client):
    assert client.post("/api/auth/password", json={"new_password": "another-pass-1"}).status_code == 400
    wrong = {"new_password": "another-pass-1", "current_password": "wrong-password"}
    assert client.post("/api/auth/password", json=wrong).status_code == 400
    right = {"new_password": "another-pass-1", "current_password": PASSWORD}
    assert client.post("/api/auth/password", json=right).status_code == 200


def test_password_change_ends_other_sessions(client):
    second = TestClient(main.app)
    second.post("/api/auth/login", json={"email": "owner@acme.test", "password": PASSWORD})
    assert second.get("/api/auth/me").status_code == 200
    client.post("/api/auth/password", json={"new_password": "another-pass-1", "current_password": PASSWORD})
    assert second.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me").status_code == 200


def test_short_new_password_rejected(fresh_owner):
    assert fresh_owner.post("/api/auth/password", json={"new_password": "short"}).status_code == 422


def test_password_change_needs_login(pg):
    assert TestClient(main.app).post("/api/auth/password", json={"new_password": PASSWORD}).status_code == 401
