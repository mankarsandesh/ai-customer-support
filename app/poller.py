"""Poll every connected inbox forever. Runs as its own process, never inside the API.

    uv run python -m app.poller

Each company with a stored Gmail connection is polled with its own token. The inbox configured in
.env (GOOGLE_REFRESH_TOKEN, for the company GMAIL_COMPANY_SLUG) is still polled when that company has
no stored connection.
"""

import logging
import time
from collections.abc import Callable

from app import crypto, db, gmail_auth
from app.config import get_settings
from app.domain import Company
from app.gmail import Gmail
from app.pipeline import handle_message

log = logging.getLogger("app.poller")

MakeGmail = Callable[[], Gmail]


def inbox_company() -> Company:
    """The company the .env inbox belongs to (GMAIL_COMPANY_SLUG)."""
    slug = get_settings().gmail_company_slug
    company = db.get_company_by_slug(slug)
    if company is None:
        raise RuntimeError(f"No company with slug {slug!r}. Set GMAIL_COMPANY_SLUG.")
    return company


def _stored(encrypted: str) -> MakeGmail:
    return lambda: Gmail(refresh_token=crypto.decrypt(encrypted))


def _env_inbox() -> Company | None:
    """The .env inbox's company, when it has a token and no stored connection of its own."""
    s = get_settings()
    if not s.google_refresh_token:
        return None
    company = db.get_company_by_slug(s.gmail_company_slug)
    if company is None or db.get_gmail_connection(company.id) is not None:
        return None
    return company


def inboxes() -> list[tuple[Company, MakeGmail]]:
    found = [(company, _stored(conn["refresh_token_encrypted"]))
             for company, conn in db.list_connected_companies()]
    env = _env_inbox()
    if env is not None:
        found.append((env, Gmail))
    return found


def inbox_for(company: Company) -> MakeGmail | None:
    """How to open this company's inbox, or None when it has no working connection."""
    conn = db.get_gmail_connection(company.id)
    if conn is not None:
        return _stored(conn["refresh_token_encrypted"]) if conn["status"] == "connected" else None
    env = _env_inbox()
    return Gmail if env is not None and env.id == company.id else None


def poll_once(gmail: Gmail, company: Company) -> int:
    ids = gmail.list_new_message_ids()
    for message_id in ids:
        try:
            handle_message(gmail, message_id, company)
        except Exception:  # one bad email must not stop the batch
            log.exception("Unhandled error for %s", message_id)
    return len(ids)


def poll_company(company: Company, make_gmail: MakeGmail) -> int:
    """Poll one company. A revoked token marks the connection 'needs_reconnect' instead of failing."""
    try:
        return poll_once(make_gmail(), company)
    except Exception as exc:
        if not gmail_auth.is_revoked(exc):
            raise
        log.warning("%s: Gmail access was revoked; reconnect with scripts.connect_gmail", company.slug)
        db.mark_gmail_needs_reconnect(company.id, str(exc))
        return 0


def poll_all() -> int:
    total = 0
    for company, make_gmail in inboxes():
        try:
            total += poll_company(company, make_gmail)
        except Exception:  # one company's trouble must not stop the others
            log.exception("Poll failed for %s", company.slug)
    return total


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    interval = get_settings().poll_interval_seconds
    log.info("Poller started, every %ss", interval)
    while True:
        count = poll_all()
        if count:
            log.info("Handled %s message(s)", count)
        time.sleep(interval)


if __name__ == "__main__":
    main()
