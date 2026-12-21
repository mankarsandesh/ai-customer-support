"""Company isolation in SQL, against a real Postgres (TEST_DATABASE_URL)."""

import pytest

from app import db


def two_companies():
    return db.create_company("acme", "Acme"), db.create_company("bolt", "Bolt")


def test_migration_creates_default_company(pg):
    assert db.get_company_by_slug("default").name == "My company"


def test_knowledge_base_is_per_company(pg):
    acme, bolt = two_companies()
    entry = db.create_kb_entry(acme.id, "shipping", "Times", "3 days")
    assert db.create_kb_entry(acme.id, "shipping", "Times", "again") is None  # duplicate title
    assert db.create_kb_entry(bolt.id, "shipping", "Times", "5 days") is not None  # same title, other company

    assert db.list_sections(acme.id) == ["shipping"]
    assert [r["content"] for r in db.get_section(bolt.id, "shipping")] == ["5 days"]
    assert db.update_kb_entry(bolt.id, entry["id"], "Times", "hacked") is None
    assert db.delete_kb_entry(bolt.id, entry["id"]) is False
    assert db.get_section(acme.id, "shipping")[0]["content"] == "3 days"
    assert db.delete_kb_entry(acme.id, entry["id"]) is True


def test_tickets_messages_and_events_are_per_company(pg):
    acme, bolt = two_companies()
    ticket = db.upsert_ticket(acme.id, "thread-1", "jane@c.test", "Hi")
    db.add_message(acme.id, ticket, "m1", "in", "jane@c.test", "Hello")
    db.start_event(acme.id, "m1")

    assert [t["id"] for t in db.list_tickets(acme.id)] == [ticket]
    assert db.list_tickets(bolt.id) == []
    assert db.list_messages(bolt.id, ticket) == []
    assert db.list_events(bolt.id) == []
    db.update_ticket(bolt.id, ticket, status="escalated", category="x")
    assert db.list_tickets(acme.id)[0]["status"] == "open"


def test_update_company_only_allows_profile_fields(pg):
    acme, _ = two_companies()
    updated = db.update_company(acme.id, business="We sell kites", sections={"kites": "sizes"})
    assert updated.sections == {"kites": "sizes"} and updated.business == "We sell kites"
    with pytest.raises(ValueError):
        db.update_company(acme.id, slug="default")


def test_migration_is_rerunnable_and_keeps_existing_companies_onboarded(pg):
    import psycopg

    from tests.conftest import MIGRATIONS

    with psycopg.connect(pg, autocommit=True) as conn:
        for path in MIGRATIONS:
            conn.execute(path.read_text())
    assert db.get_company_by_slug("default").onboarded is True


def test_same_gmail_ids_in_two_companies(pg):
    acme, bolt = two_companies()
    a = db.upsert_ticket(acme.id, "thread-1", "jane@c.test", "Hi")
    b = db.upsert_ticket(bolt.id, "thread-1", "jane@c.test", "Hi")
    assert a != b
    db.add_message(acme.id, a, "m1", "in", "jane@c.test", "Hello")
    db.add_message(bolt.id, b, "m1", "in", "jane@c.test", "Hello")
    assert len(db.list_messages(acme.id, a)) == 1 and len(db.list_messages(bolt.id, b)) == 1
    assert db.start_event(acme.id, "m1") == 1
    assert db.start_event(bolt.id, "m1") == 1
    assert db.start_event(acme.id, "m1") is None


def test_gmail_connection_lifecycle(pg):
    acme, bolt = two_companies()
    db.save_gmail_connection(acme.id, "support@acme.test", "cipher")
    assert db.get_gmail_connection(acme.id)["status"] == "connected"
    assert db.get_gmail_connection(bolt.id) is None
    assert [c.name for c, _ in db.list_connected_companies()] == ["Acme"]

    db.mark_gmail_needs_reconnect(acme.id, "invalid_grant")
    conn = db.get_gmail_connection(acme.id)
    assert conn["status"] == "needs_reconnect" and conn["last_error"] == "invalid_grant"
    assert db.list_connected_companies() == []

    db.save_gmail_connection(acme.id, "support@acme.test", "cipher2")
    conn = db.get_gmail_connection(acme.id)
    assert conn["status"] == "connected" and conn["last_error"] is None
    assert conn["refresh_token_encrypted"] == "cipher2"

    assert db.delete_gmail_connection(acme.id) is True
    assert db.delete_gmail_connection(acme.id) is False


def test_new_company_fields(pg):
    kc = db.create_company("kc", "Kitecraft", "online-store", "support@kc.test", onboarded=False)
    got = db.get_company(kc.id)
    assert (got.category, got.support_email, got.onboarded) == ("online-store", "support@kc.test", False)
    assert got.public()["category"] == "online-store" and got.public()["onboarded"] is False
    assert db.mark_onboarded(kc.id).onboarded is True
    assert [c.slug for c in db.list_companies()] == ["kc", "default"]  # by name: Kitecraft, My company


def test_must_change_password_flag(pg):
    acme, _ = two_companies()
    user = db.create_user(acme.id, "a@acme.test", "hash", must_change_password=True)
    assert db.must_change_password(user.id) is True
    db.set_password(user.id, "hash2")
    assert db.must_change_password(user.id) is False
    assert db.get_password_hash(user.id) == "hash2"
