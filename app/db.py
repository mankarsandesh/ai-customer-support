"""Postgres (Supabase) access. Plain SQL through psycopg, one connection per call.

Every function that touches company data takes `company_id` first and filters on it,
so one company can never read or change another company's rows.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.config import get_settings
from app.domain import Company, User


@contextmanager
def connect() -> Iterator[psycopg.Connection]:
    # prepare_threshold=None keeps it compatible with Supabase's pooler.
    with psycopg.connect(
        get_settings().database_url, row_factory=dict_row, prepare_threshold=None
    ) as conn:
        yield conn


# --------------------------------------------------------------- companies

COMPANY_FIELDS = ("name", "business", "tone", "escalation_rules", "sections")


def create_company(
    slug: str, name: str, category: str = "other", support_email: str | None = None,
    onboarded: bool = True,
) -> Company:
    with connect() as conn:
        row = conn.execute(
            "insert into companies (slug, name, category, support_email, onboarded_at) "
            "values (%s, %s, %s, %s, case when %s then now() end) returning *",
            (slug, name, category, support_email, onboarded),
        ).fetchone()
    return Company.from_row(row)


def list_companies() -> list[Company]:
    with connect() as conn:
        rows = conn.execute("select * from companies order by name").fetchall()
    return [Company.from_row(r) for r in rows]


def set_support_email(company_id: int, email: str) -> Company:
    with connect() as conn:
        row = conn.execute(
            "update companies set support_email = %s where id = %s returning *", (email, company_id)
        ).fetchone()
    if row is None:
        raise LookupError(f"No company {company_id}")
    return Company.from_row(row)


def mark_onboarded(company_id: int) -> Company:
    with connect() as conn:
        row = conn.execute(
            "update companies set onboarded_at = coalesce(onboarded_at, now()) where id = %s returning *",
            (company_id,),
        ).fetchone()
    if row is None:
        raise LookupError(f"No company {company_id}")
    return Company.from_row(row)


def slug_taken(slug: str) -> bool:
    with connect() as conn:
        return conn.execute("select 1 from companies where slug = %s", (slug,)).fetchone() is not None


def get_company(company_id: int) -> Company:
    with connect() as conn:
        row = conn.execute("select * from companies where id = %s", (company_id,)).fetchone()
    if row is None:
        raise LookupError(f"No company {company_id}")
    return Company.from_row(row)


def get_company_by_slug(slug: str) -> Company | None:
    with connect() as conn:
        row = conn.execute("select * from companies where slug = %s", (slug,)).fetchone()
    return Company.from_row(row) if row else None


def update_company(company_id: int, **fields: Any) -> Company:
    unknown = set(fields) - set(COMPANY_FIELDS)
    if unknown:
        raise ValueError(f"Unknown company fields: {sorted(unknown)}")
    if not fields:
        return get_company(company_id)
    if "sections" in fields:
        fields["sections"] = Jsonb(fields["sections"])
    assignments = ", ".join(f"{name} = %s" for name in fields)  # names checked above
    with connect() as conn:
        row = conn.execute(
            f"update companies set {assignments} where id = %s returning *",
            (*fields.values(), company_id),
        ).fetchone()
    return Company.from_row(row)


# ------------------------------------------------------- users and sessions


def create_user(
    company_id: int, email: str, password_hash: str, must_change_password: bool = False
) -> User:
    with connect() as conn:
        row = conn.execute(
            "insert into users (company_id, email, password_hash, must_change_password) "
            "values (%s, %s, %s, %s) returning id, company_id, email",
            (company_id, email, password_hash, must_change_password),
        ).fetchone()
    return User(**row)


def email_taken(email: str) -> bool:
    with connect() as conn:
        row = conn.execute("select 1 from users where lower(email) = lower(%s)", (email,)).fetchone()
    return row is not None


def get_user_by_email(email: str) -> dict[str, Any] | None:
    with connect() as conn:
        return conn.execute(
            "select *, coalesce(locked_until > now(), false) as locked from users "
            "where lower(email) = lower(%s)",
            (email,),
        ).fetchone()


def record_login_failure(user_id: int, max_failures: int, lock_minutes: int) -> None:
    with connect() as conn:
        conn.execute(
            """
            update users set
                failed_logins = case when failed_logins + 1 >= %(max)s then 0 else failed_logins + 1 end,
                locked_until = case when failed_logins + 1 >= %(max)s
                    then now() + make_interval(mins => %(mins)s) else locked_until end
            where id = %(id)s
            """,
            {"max": max_failures, "mins": lock_minutes, "id": user_id},
        )


def reset_login_failures(user_id: int) -> None:
    with connect() as conn:
        conn.execute("update users set failed_logins = 0, locked_until = null where id = %s", (user_id,))


def set_password(user_id: int, password_hash: str, must_change_password: bool = False) -> None:
    with connect() as conn:
        conn.execute(
            "update users set password_hash = %s, must_change_password = %s, failed_logins = 0, "
            "locked_until = null where id = %s",
            (password_hash, must_change_password, user_id),
        )


def must_change_password(user_id: int) -> bool:
    with connect() as conn:
        row = conn.execute("select must_change_password from users where id = %s", (user_id,)).fetchone()
    return bool(row and row["must_change_password"])


def get_password_hash(user_id: int) -> str:
    with connect() as conn:
        return conn.execute("select password_hash from users where id = %s", (user_id,)).fetchone()[
            "password_hash"
        ]


def create_session(user_id: int, token_hash: str, expires_at: datetime) -> None:
    with connect() as conn:
        conn.execute(
            "insert into sessions (token_hash, user_id, expires_at) values (%s, %s, %s)",
            (token_hash, user_id, expires_at),
        )


def get_session_user(token_hash: str) -> User | None:
    with connect() as conn:
        row = conn.execute(
            "select u.id, u.company_id, u.email from sessions s join users u on u.id = s.user_id "
            "where s.token_hash = %s and s.expires_at > now()",
            (token_hash,),
        ).fetchone()
    return User(**row) if row else None


def delete_session(token_hash: str) -> None:
    with connect() as conn:
        conn.execute("delete from sessions where token_hash = %s", (token_hash,))


def delete_other_sessions(user_id: int, keep_token_hash: str) -> None:
    with connect() as conn:
        conn.execute(
            "delete from sessions where user_id = %s and token_hash <> %s", (user_id, keep_token_hash)
        )


# ------------------------------------------------------- gmail connections


def save_gmail_connection(company_id: int, email: str, refresh_token_encrypted: str) -> None:
    with connect() as conn:
        conn.execute(
            """
            insert into gmail_connections (company_id, email, refresh_token_encrypted)
            values (%s, %s, %s)
            on conflict (company_id) do update set
                email = excluded.email, refresh_token_encrypted = excluded.refresh_token_encrypted,
                status = 'connected', last_error = null, connected_at = now(), updated_at = now()
            """,
            (company_id, email, refresh_token_encrypted),
        )


def get_gmail_connection(company_id: int) -> dict[str, Any] | None:
    with connect() as conn:
        return conn.execute(
            "select * from gmail_connections where company_id = %s", (company_id,)
        ).fetchone()


def list_connected_companies() -> list[tuple[Company, dict[str, Any]]]:
    with connect() as conn:
        rows = conn.execute(
            "select c.*, g.email as gmail_email, g.refresh_token_encrypted, g.status as gmail_status "
            "from gmail_connections g join companies c on c.id = g.company_id "
            "where g.status = 'connected' order by c.name"
        ).fetchall()
    return [
        (
            Company.from_row(r),
            {"email": r["gmail_email"], "refresh_token_encrypted": r["refresh_token_encrypted"],
             "status": r["gmail_status"]},
        )
        for r in rows
    ]


def mark_gmail_needs_reconnect(company_id: int, error: str) -> None:
    with connect() as conn:
        conn.execute(
            "update gmail_connections set status = 'needs_reconnect', last_error = %s, updated_at = now() "
            "where company_id = %s",
            (error[:2000], company_id),
        )


def delete_gmail_connection(company_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute("delete from gmail_connections where company_id = %s", (company_id,))
    return cur.rowcount > 0


# ------------------------------------------------------------------ events


def start_event(company_id: int, message_id: str) -> int | None:
    """Claim a message for processing.

    Returns the attempt number, or None when the message is already being
    processed or is done. A failed message is claimed again, with attempts + 1.
    """
    with connect() as conn:
        row = conn.execute(
            """
            insert into events (company_id, gmail_message_id) values (%s, %s)
            on conflict (company_id, gmail_message_id) do update
                set status = 'processing', attempts = events.attempts + 1,
                    error = null, updated_at = now()
                where events.status = 'failed'
            returning attempts
            """,
            (company_id, message_id),
        ).fetchone()
    return row["attempts"] if row else None


def finish_event(
    company_id: int, message_id: str, status: str, result: dict[str, Any] | None = None
) -> None:
    with connect() as conn:
        conn.execute(
            "update events set status = %s, result = %s, updated_at = now() "
            "where company_id = %s and gmail_message_id = %s",
            (status, Jsonb(result) if result is not None else None, company_id, message_id),
        )


def fail_event(company_id: int, message_id: str, error: str) -> int:
    with connect() as conn:
        row = conn.execute(
            "update events set status = 'failed', error = %s, updated_at = now() "
            "where company_id = %s and gmail_message_id = %s returning attempts",
            (error[:2000], company_id, message_id),
        ).fetchone()
    return row["attempts"] if row else 0


def list_events(company_id: int, limit: int = 100) -> list[dict[str, Any]]:
    with connect() as conn:
        return conn.execute(
            "select * from events where company_id = %s order by created_at desc limit %s",
            (company_id, limit),
        ).fetchall()


# ----------------------------------------------------------------- tickets


def upsert_ticket(company_id: int, thread_id: str, customer_email: str, subject: str) -> int:
    with connect() as conn:
        row = conn.execute(
            """
            insert into tickets (company_id, gmail_thread_id, customer_email, subject)
            values (%s, %s, %s, %s)
            on conflict (company_id, gmail_thread_id) do update set updated_at = now()
            returning id
            """,
            (company_id, thread_id, customer_email, subject),
        ).fetchone()
    return row["id"]


def update_ticket(
    company_id: int, ticket_id: int, *, status: str, category: str | None,
    proposed_action: str | None = None,
) -> None:
    with connect() as conn:
        conn.execute(
            "update tickets set status = %s, category = %s, proposed_action = %s, "
            "updated_at = now() where company_id = %s and id = %s",
            (status, category, proposed_action, company_id, ticket_id),
        )


def list_tickets(company_id: int, limit: int = 100) -> list[dict[str, Any]]:
    with connect() as conn:
        return conn.execute(
            "select * from tickets where company_id = %s order by updated_at desc limit %s",
            (company_id, limit),
        ).fetchall()


def add_message(
    company_id: int, ticket_id: int, message_id: str, direction: str, sender: str, body: str
) -> None:
    with connect() as conn:
        conn.execute(
            "insert into messages (company_id, ticket_id, gmail_message_id, direction, sender, body) "
            "values (%s, %s, %s, %s, %s, %s) on conflict (company_id, gmail_message_id) do nothing",
            (company_id, ticket_id, message_id, direction, sender, body),
        )


def list_messages(company_id: int, ticket_id: int) -> list[dict[str, Any]]:
    with connect() as conn:
        return conn.execute(
            "select * from messages where company_id = %s and ticket_id = %s order by created_at",
            (company_id, ticket_id),
        ).fetchall()


# ---------------------------------------------------------- knowledge base


def list_sections(company_id: int) -> list[str]:
    with connect() as conn:
        rows = conn.execute(
            "select distinct section from knowledge_base where company_id = %s order by section",
            (company_id,),
        )
        return [r["section"] for r in rows.fetchall()]


def get_section(company_id: int, section: str) -> list[dict[str, Any]]:
    with connect() as conn:
        return conn.execute(
            "select title, content from knowledge_base where company_id = %s and section = %s "
            "order by id",
            (company_id, section),
        ).fetchall()


def list_kb_entries(company_id: int) -> list[dict[str, Any]]:
    with connect() as conn:
        return conn.execute(
            "select * from knowledge_base where company_id = %s order by section, id", (company_id,)
        ).fetchall()


def create_kb_entry(company_id: int, section: str, title: str, content: str) -> dict[str, Any] | None:
    """Returns None when the topic already has an entry with this title."""
    with connect() as conn:
        return conn.execute(
            "insert into knowledge_base (company_id, section, title, content) values (%s, %s, %s, %s) "
            "on conflict (company_id, section, title) do nothing returning *",
            (company_id, section, title, content),
        ).fetchone()


def upsert_kb_entry(company_id: int, section: str, title: str, content: str) -> None:
    with connect() as conn:
        conn.execute(
            """
            insert into knowledge_base (company_id, section, title, content) values (%s, %s, %s, %s)
            on conflict (company_id, section, title) do update
                set content = excluded.content, updated_at = now()
            """,
            (company_id, section, title, content),
        )


def update_kb_entry(company_id: int, entry_id: int, title: str, content: str) -> dict[str, Any] | None:
    with connect() as conn:
        return conn.execute(
            "update knowledge_base set title = %s, content = %s, updated_at = now() "
            "where company_id = %s and id = %s returning *",
            (title, content, company_id, entry_id),
        ).fetchone()


def delete_kb_entry(company_id: int, entry_id: int) -> bool:
    with connect() as conn:
        row = conn.execute(
            "delete from knowledge_base where company_id = %s and id = %s returning id",
            (company_id, entry_id),
        ).fetchone()
    return row is not None

