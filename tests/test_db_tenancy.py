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
