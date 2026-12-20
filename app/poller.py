"""Poll the inbox forever. Runs as its own process, never inside the API.

    uv run python -m app.poller
"""

import logging
import time

from app import db
from app.config import get_settings
from app.domain import Company
from app.gmail import Gmail
from app.pipeline import handle_message

log = logging.getLogger("app.poller")


def inbox_company() -> Company:
    """The company this Gmail inbox belongs to (GMAIL_COMPANY_SLUG)."""
    slug = get_settings().gmail_company_slug
    company = db.get_company_by_slug(slug)
    if company is None:
        raise RuntimeError(f"No company with slug {slug!r}. Set GMAIL_COMPANY_SLUG.")
    return company


def poll_once(gmail: Gmail | None = None, company: Company | None = None) -> int:
    gmail = gmail or Gmail()
    company = company or inbox_company()
    ids = gmail.list_new_message_ids()
    for message_id in ids:
        try:
            handle_message(gmail, message_id, company)
        except Exception:  # one bad email must not stop the batch
            log.exception("Unhandled error for %s", message_id)
    return len(ids)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    interval = get_settings().poll_interval_seconds
    log.info("Poller started, every %ss", interval)
    while True:
        try:
            count = poll_once()
            if count:
                log.info("Handled %s message(s)", count)
        except Exception:
            log.exception("Poll failed")
        time.sleep(interval)


if __name__ == "__main__":
    main()
