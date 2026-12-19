"""Postgres (Supabase) access. Plain SQL through psycopg, one connection per call."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.config import get_settings


@contextmanager
def connect() -> Iterator[psycopg.Connection]:
    # prepare_threshold=None keeps it compatible with Supabase's pooler.
    with psycopg.connect(
        get_settings().database_url, row_factory=dict_row, prepare_threshold=None
    ) as conn:
        yield conn


# ------------------------------------------------------------------ events


def start_event(message_id: str) -> int | None:
    """Claim a message for processing.

    Returns the attempt number, or None when the message is already being
    processed or is done. A failed message is claimed again, with attempts + 1.
    """
    with connect() as conn:
        row = conn.execute(
            """
            insert into events (gmail_message_id) values (%s)
            on conflict (gmail_message_id) do update
                set status = 'processing', attempts = events.attempts + 1,
                    error = null, updated_at = now()
                where events.status = 'failed'
            returning attempts
            """,
            (message_id,),
        ).fetchone()
    return row["attempts"] if row else None


def finish_event(message_id: str, status: str, result: dict[str, Any] | None = None) -> None:
    with connect() as conn:
        conn.execute(
            "update events set status = %s, result = %s, updated_at = now() "
            "where gmail_message_id = %s",
            (status, Jsonb(result) if result is not None else None, message_id),
        )


def fail_event(message_id: str, error: str) -> int:
    with connect() as conn:
        row = conn.execute(
            "update events set status = 'failed', error = %s, updated_at = now() "
            "where gmail_message_id = %s returning attempts",
            (error[:2000], message_id),
        ).fetchone()
    return row["attempts"] if row else 0


def list_events(limit: int = 100) -> list[dict[str, Any]]:
    with connect() as conn:
        return conn.execute(
            "select * from events order by created_at desc limit %s", (limit,)
        ).fetchall()


# ----------------------------------------------------------------- tickets


def upsert_ticket(thread_id: str, customer_email: str, subject: str) -> int:
    with connect() as conn:
        row = conn.execute(
            """
            insert into tickets (gmail_thread_id, customer_email, subject) values (%s, %s, %s)
            on conflict (gmail_thread_id) do update set updated_at = now()
            returning id
            """,
            (thread_id, customer_email, subject),
        ).fetchone()
    return row["id"]


def update_ticket(
    ticket_id: int, *, status: str, category: str | None, proposed_action: str | None = None
) -> None:
    with connect() as conn:
        conn.execute(
            "update tickets set status = %s, category = %s, proposed_action = %s, "
            "updated_at = now() where id = %s",
            (status, category, proposed_action, ticket_id),
        )


def list_tickets(limit: int = 100) -> list[dict[str, Any]]:
    with connect() as conn:
        return conn.execute(
            "select * from tickets order by updated_at desc limit %s", (limit,)
        ).fetchall()


def add_message(ticket_id: int, message_id: str, direction: str, sender: str, body: str) -> None:
    with connect() as conn:
        conn.execute(
            "insert into messages (ticket_id, gmail_message_id, direction, sender, body) "
            "values (%s, %s, %s, %s, %s) on conflict (gmail_message_id) do nothing",
            (ticket_id, message_id, direction, sender, body),
        )


def list_messages(ticket_id: int) -> list[dict[str, Any]]:
    with connect() as conn:
        return conn.execute(
            "select * from messages where ticket_id = %s order by created_at", (ticket_id,)
        ).fetchall()


# ---------------------------------------------------------- knowledge base


def list_sections() -> list[str]:
    with connect() as conn:
        rows = conn.execute("select distinct section from knowledge_base order by section")
        return [r["section"] for r in rows.fetchall()]


def get_section(section: str) -> list[dict[str, Any]]:
    with connect() as conn:
        return conn.execute(
            "select title, content from knowledge_base where section = %s order by id",
            (section,),
        ).fetchall()


def upsert_kb_entry(section: str, title: str, content: str) -> None:
    with connect() as conn:
        conn.execute(
            """
            insert into knowledge_base (section, title, content) values (%s, %s, %s)
            on conflict (section, title) do update
                set content = excluded.content, updated_at = now()
            """,
            (section, title, content),
        )


def list_kb_entries() -> list[dict[str, Any]]:
    with connect() as conn:
        return conn.execute("select * from knowledge_base order by section, id").fetchall()


def update_kb_entry(entry_id: int, content: str) -> dict[str, Any] | None:
    with connect() as conn:
        return conn.execute(
            "update knowledge_base set content = %s, updated_at = now() where id = %s returning *",
            (content, entry_id),
        ).fetchone()
