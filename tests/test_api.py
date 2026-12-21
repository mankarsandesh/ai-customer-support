"""Dashboard API: every route is scoped to the signed-in company (real Postgres)."""

import pytest
from fastapi.testclient import TestClient

from app import db, main
from app.ai.schemas import Decision
from app.config import get_settings
from tests.conftest import make_company


@pytest.fixture
def acme(pg, monkeypatch):
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    get_settings.cache_clear()
    c = make_company("Acme", "owner@acme.test")
    c.put("/api/settings", json={"sections": {"kites": "kite sizes", "shipping": "delivery"}})
    return c


@pytest.fixture
def bolt(acme):
    return make_company("Bolt", "owner@bolt.test")


def test_health_is_public():
    assert TestClient(main.app).get("/health").json() == {"status": "ok"}


def test_api_requires_login(pg):
    c = TestClient(main.app)
    for path in ("/api/tickets", "/api/events", "/api/knowledge-base", "/api/settings"):
        assert c.get(path).status_code == 401
    assert c.post("/api/try", json={"body": "hi"}).status_code == 401


def test_settings_round_trip(acme):
    r = acme.put("/api/settings", json={"business": "We sell kites", "tone": "Cheerful"})
    s = acme.get("/api/settings").json()
    assert r.status_code == 200 and s["business"] == "We sell kites" and s["tone"] == "Cheerful"
    assert s["sections"] == {"kites": "kite sizes", "shipping": "delivery"}
    assert s["inbox"] == {"status": "waiting", "email": None}


@pytest.mark.parametrize("bad", ["Kites", "a", "other", "kites!", "x" * 41])
def test_bad_topic_names_are_rejected(acme, bad):
    assert acme.put("/api/settings", json={"sections": {bad: "x"}}).status_code == 422


def test_kb_create_edit_delete(acme):
    r = acme.post("/api/knowledge-base", json={"section": "kites", "title": "Sizes", "content": "S, M, L"})
    assert r.status_code == 201
    entry = r.json()
    edited = acme.put(f"/api/knowledge-base/{entry['id']}", json={"title": "Kite sizes", "content": "S, M"})
    assert edited.json()["title"] == "Kite sizes" and edited.json()["content"] == "S, M"
    assert acme.delete(f"/api/knowledge-base/{entry['id']}").status_code == 200
    assert acme.get("/api/knowledge-base").json() == []


def test_kb_entry_needs_a_known_topic_and_unique_title(acme):
    assert acme.post("/api/knowledge-base",
                     json={"section": "boats", "title": "T", "content": "c"}).status_code == 422
    acme.post("/api/knowledge-base", json={"section": "kites", "title": "Sizes", "content": "c"})
    dup = acme.post("/api/knowledge-base", json={"section": "kites", "title": "Sizes", "content": "c"})
    assert dup.status_code == 409
    other = acme.post("/api/knowledge-base",
                      json={"section": "kites", "title": "Care", "content": "c"}).json()
    assert acme.put(f"/api/knowledge-base/{other['id']}",
                    json={"title": "Sizes", "content": "c"}).status_code == 409


def test_topic_with_entries_cannot_be_removed(acme):
    acme.post("/api/knowledge-base", json={"section": "kites", "title": "Sizes", "content": "c"})
    r = acme.put("/api/settings", json={"sections": {"shipping": "delivery"}})
    assert r.status_code == 409 and "kites" in r.json()["detail"]


def test_other_company_ids_return_404(acme, bolt):
    entry = acme.post("/api/knowledge-base",
                      json={"section": "kites", "title": "Sizes", "content": "c"}).json()
    url = f"/api/knowledge-base/{entry['id']}"
    assert bolt.put(url, json={"title": "x", "content": "x"}).status_code == 404
    assert bolt.delete(url).status_code == 404
    assert bolt.get("/api/knowledge-base").json() == []
    assert bolt.get("/api/settings").json()["sections"] == {}
    ticket = db.upsert_ticket(db.get_company_by_slug("acme").id, "t1", "jane@c.test", "Hi")
    assert bolt.get(f"/api/tickets/{ticket}/messages").json() == []
    assert bolt.get("/api/tickets").json() == []


def test_try_runs_the_ai_with_the_company_context(acme, monkeypatch):
    seen = {}

    def fake_decide(email, ctx, **_):
        seen.update(email=email, company=ctx.company.name, sections=list(ctx.sections))
        return Decision(action="reply", section="kites", reply="Take the M.", reason="sizes")

    monkeypatch.setattr("app.ai.decide.decide", fake_decide)
    r = acme.post("/api/try", json={"subject": "Size?", "body": "Which kite for a child?"})
    assert r.status_code == 200 and r.json()["reply"] == "Take the M."
    assert seen["company"] == "Acme" and seen["sections"] == ["kites", "shipping", "other"]
    assert "Which kite for a child?" in seen["email"]


def test_try_reports_ai_failure_as_502(acme, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("model down")

    monkeypatch.setattr("app.ai.decide.decide", boom)
    assert acme.post("/api/try", json={"body": "hi"}).status_code == 502


def test_poll_requires_a_connected_inbox(acme):
    r = acme.post("/api/poll")
    assert r.status_code == 403 and r.json()["detail"] == "No inbox is connected to this company"


def test_inbox_state_reflects_connection(acme):
    company = db.get_company_by_slug("acme")
    db.save_gmail_connection(company.id, "support@acme.test", "cipher")
    assert acme.get("/api/settings").json()["inbox"] == {"status": "connected", "email": "support@acme.test"}
    db.mark_gmail_needs_reconnect(company.id, "invalid_grant")
    inbox = acme.get("/api/settings").json()["inbox"]
    assert inbox == {"status": "needs_reconnect", "email": "support@acme.test"}


def test_env_inbox_company_counts_as_connected(acme, monkeypatch):
    monkeypatch.setenv("GMAIL_COMPANY_SLUG", "acme")
    monkeypatch.setenv("GOOGLE_REFRESH_TOKEN", "1//env")
    get_settings.cache_clear()
    assert acme.get("/api/settings").json()["inbox"] == {"status": "connected", "email": None}


@pytest.fixture
def newco(pg, monkeypatch):
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    get_settings.cache_clear()
    return make_company("Newco", "owner@newco.test", onboarded=False, category="online-store")


def test_onboarding_suggestions_follow_category(newco):
    s = newco.get("/api/onboarding/suggestions").json()
    assert "shipping" in s["topics"] and s["tone"]


GOOD_ONBOARDING = {"business": "We sell kites", "tone": "Friendly", "escalation_rules": "",
                   "sections": {"shipping": "delivery"}}


@pytest.mark.parametrize("missing", [{"business": "  "}, {"sections": {}}])
def test_onboarding_complete_requires_business_and_a_topic(newco, missing):
    r = newco.post("/api/onboarding/complete", json={**GOOD_ONBOARDING, **missing})
    assert r.status_code == 422
    assert newco.get("/api/auth/me").json()["company"]["onboarded"] is False


def test_onboarding_complete_saves_and_marks_onboarded(newco):
    r = newco.post("/api/onboarding/complete", json=GOOD_ONBOARDING)
    assert r.status_code == 200 and r.json()["business"] == "We sell kites"
    assert r.json()["inbox"]["status"] == "waiting"
    me = newco.get("/api/auth/me").json()
    assert me["company"]["onboarded"] is True and me["company"]["sections"] == {"shipping": "delivery"}


def test_onboarding_complete_rejects_bad_topic(newco):
    bad = {**GOOD_ONBOARDING, "sections": {"Bad Topic": "x"}}
    assert newco.post("/api/onboarding/complete", json=bad).status_code == 422
