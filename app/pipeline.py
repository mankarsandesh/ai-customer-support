"""Handle one inbound Gmail message end to end."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from app import db
from app.ai.context import CompanyContext
from app.ai.decide import decide as default_decide
from app.ai.knowledge import DbKnowledgeBase
from app.ai.schemas import Decision
from app.config import get_settings
from app.domain import Company
from app.gmail import (
    ESCALATED_LABEL,
    PROCESSED_LABEL,
    Gmail,
    format_thread,
    get_body,
    get_headers,
    has_attachments,
    is_automated,
    sender_address,
    strip_quoted,
)

log = logging.getLogger(__name__)

Decide = Callable[..., Decision]


def handle_message(
    gmail: Gmail, message_id: str, company: Company, decide: Decide = default_decide
) -> str:
    """Process one message for `company`. Returns the event status. Safe to call more than once."""
    settings = get_settings()
    attempt = db.start_event(company.id, message_id)
    if attempt is None:
        log.info("%s already handled", message_id)
        gmail.add_label(message_id, PROCESSED_LABEL)
        return "duplicate"

    try:
        status, result = _process(gmail, message_id, company, decide, settings.send_replies)
    except Exception as exc:
        attempts = db.fail_event(company.id, message_id, repr(exc))
        log.exception("%s failed (attempt %s)", message_id, attempts)
        if attempts >= settings.max_attempts:
            # Stop retrying forever; the failure stays visible in the events table.
            gmail.add_label(message_id, PROCESSED_LABEL)
        return "failed"

    db.finish_event(company.id, message_id, status, result)
    gmail.add_label(message_id, PROCESSED_LABEL)
    return status


def _process(
    gmail: Gmail, message_id: str, company: Company, decide: Decide, send: bool
) -> tuple[str, dict[str, Any]]:
    message = gmail.get_message(message_id)
    headers = get_headers(message)
    sender = sender_address(message)
    subject = headers.get("subject", "")
    log.info("%s from %s: %s", message_id, sender, subject)

    # Guards that run before any model call.
    if sender == gmail.address:
        return "skipped", {"reason": "own message"}
    if is_automated(message):
        return "skipped", {"reason": "automated sender"}

    ticket_id = db.upsert_ticket(company.id, message["threadId"], sender, subject)
    db.add_message(company.id, ticket_id, message_id, "in", sender, strip_quoted(get_body(message)))

    thread = gmail.get_thread(message["threadId"])
    if gmail.is_escalated(thread):
        # A colleague owns this thread until they remove the needs-human label.
        return "skipped", {"reason": "thread escalated", "ticket_id": ticket_id}

    email = format_thread(thread, gmail.address, company.name)
    ctx = CompanyContext(company, DbKnowledgeBase(company.id))
    decision = decide(email, ctx, has_attachments=has_attachments(message))

    if send:
        sent = gmail.send_reply(message, decision.reply)
        out_id = sent["id"]
    else:
        draft = gmail.create_draft(message, decision.reply)
        out_id = f"draft:{draft['id']}"
    db.add_message(company.id, ticket_id, out_id, "out", gmail.address, decision.reply)

    if decision.action == "escalate":
        gmail.add_label(message_id, ESCALATED_LABEL)
        db.update_ticket(
            company.id, ticket_id, status="escalated", category=decision.section,
            proposed_action=decision.proposed_action,
        )
    else:
        db.update_ticket(company.id, ticket_id, status="answered", category=decision.section)

    return "processed", {
        "ticket_id": ticket_id,
        "sent": send,
        **decision.model_dump(),
    }
