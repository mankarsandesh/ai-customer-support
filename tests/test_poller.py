"""Polling every connected company. Database and Gmail are replaced with fakes."""

import pytest
from cryptography.fernet import Fernet
from google.auth.exceptions import RefreshError

from app import crypto, poller
from app.config import get_settings
from app.domain import Company

ACME = Company(id=1, slug="acme", name="Acme", support_email="s@acme.test")
BOLT = Company(id=2, slug="bolt", name="Bolt", support_email="s@bolt.test")
DEFAULT = Company(id=3, slug="default", name="My company")


@pytest.fixture
def marked(monkeypatch):
    calls = []
    monkeypatch.setattr("app.db.mark_gmail_needs_reconnect", lambda cid, err: calls.append((cid, err)))
    return calls


def test_poll_all_continues_after_one_company_fails(monkeypatch):
    def fake_poll_once(gmail, company):
        if company is ACME:
            raise RuntimeError("Gmail API down")
        return 2

    monkeypatch.setattr(poller, "poll_once", fake_poll_once)
    monkeypatch.setattr(poller, "inboxes", lambda: [(ACME, object), (BOLT, object)])
    assert poller.poll_all() == 2


def test_revoked_token_marks_needs_reconnect(monkeypatch, marked):
    def revoked():
        raise RefreshError("invalid_grant: Token has been expired or revoked.")

    polled = []
    monkeypatch.setattr(poller, "poll_once", lambda gmail, company: polled.append(company.slug) or 1)
    monkeypatch.setattr(poller, "inboxes", lambda: [(ACME, revoked), (BOLT, object)])
    assert poller.poll_all() == 1
    assert polled == ["bolt"]
    assert marked == [(ACME.id, "invalid_grant: Token has been expired or revoked.")]


def test_other_refresh_errors_are_not_treated_as_revoked(monkeypatch, marked):
    def flaky():
        raise RefreshError("temporarily_unavailable")

    with pytest.raises(RefreshError):
        poller.poll_company(ACME, flaky)
    assert marked == []


@pytest.fixture
def stored(monkeypatch):
    """Acme has a stored connection; the default company is the .env inbox."""
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    get_settings.cache_clear()
    connections = {ACME.id: {"email": "s@acme.test", "status": "connected",
                             "refresh_token_encrypted": crypto.encrypt("1//acme")}}
    def connected():
        return [(c, connections[c.id]) for c in (ACME,) if connections[c.id]["status"] == "connected"]

    monkeypatch.setattr("app.db.list_connected_companies", connected)
    monkeypatch.setattr("app.db.get_gmail_connection", lambda cid: connections.get(cid))
    monkeypatch.setattr("app.db.get_company_by_slug", lambda slug: DEFAULT if slug == "default" else None)
    built = []
    monkeypatch.setattr(poller, "Gmail", lambda refresh_token=None: built.append(refresh_token) or "gmail")
    return connections, built


def test_stored_connection_uses_its_own_decrypted_token(stored):
    _, built = stored
    (company, make), = poller.inboxes()
    assert company is ACME and make() == "gmail" and built == ["1//acme"]


def test_env_inbox_used_only_without_stored_connection(stored, monkeypatch):
    connections, built = stored
    monkeypatch.setenv("GOOGLE_REFRESH_TOKEN", "1//env")
    get_settings.cache_clear()
    companies = [c for c, _ in poller.inboxes()]
    assert companies == [ACME, DEFAULT]
    next(make for c, make in poller.inboxes() if c is DEFAULT)()
    assert built == [None]  # Gmail() with no token reads GOOGLE_REFRESH_TOKEN

    connections[DEFAULT.id] = {"email": "x@y.test", "status": "needs_reconnect",
                               "refresh_token_encrypted": "c"}
    assert [c for c, _ in poller.inboxes()] == [ACME]


def test_inbox_for(stored, monkeypatch):
    connections, _ = stored
    assert poller.inbox_for(ACME) is not None
    assert poller.inbox_for(BOLT) is None  # waiting
    connections[ACME.id]["status"] = "needs_reconnect"
    assert poller.inbox_for(ACME) is None
    assert poller.inbox_for(DEFAULT) is None  # no .env token
    monkeypatch.setenv("GOOGLE_REFRESH_TOKEN", "1//env")
    get_settings.cache_clear()
    assert poller.inbox_for(DEFAULT) is not None
