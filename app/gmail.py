"""Thin Gmail API client plus pure helpers for parsing messages.

The `ai-processed` label is the only processing state kept in Gmail:
the poller lists inbox messages without it, and adds it once a message
has been handled. `needs-human` marks threads a colleague must answer.
"""

from __future__ import annotations

import base64
import re
from email.message import EmailMessage
from email.utils import parseaddr
from typing import Any

from app.config import get_settings

SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]
TOKEN_URI = "https://oauth2.googleapis.com/token"
PROCESSED_LABEL = "ai-processed"
ESCALATED_LABEL = "needs-human"
KNOWN_LABELS = (PROCESSED_LABEL, ESCALATED_LABEL)

Message = dict[str, Any]


class Gmail:
    def __init__(self, service: Any | None = None, refresh_token: str | None = None) -> None:
        if service is None:
            service = _build_service(refresh_token)
        self.service = service
        self.address = (
            self.service.users().getProfile(userId="me").execute()["emailAddress"].lower()
        )
        self.labels = self._ensure_labels()

    def _ensure_labels(self) -> dict[str, str]:
        existing = self.service.users().labels().list(userId="me").execute().get("labels", [])
        labels = {label["name"]: label["id"] for label in existing}
        for name in KNOWN_LABELS:
            if name not in labels:
                created = (
                    self.service.users()
                    .labels()
                    .create(
                        userId="me",
                        body={
                            "name": name,
                            "labelListVisibility": "labelShow",
                            "messageListVisibility": "show",
                        },
                    )
                    .execute()
                )
                labels[name] = created["id"]
        return labels

    def list_new_message_ids(self, max_results: int = 10) -> list[str]:
        resp = (
            self.service.users()
            .messages()
            .list(userId="me", q=f"in:inbox -label:{PROCESSED_LABEL}", maxResults=max_results)
            .execute()
        )
        return [m["id"] for m in resp.get("messages", [])]

    def get_message(self, message_id: str) -> Message:
        return (
            self.service.users().messages().get(userId="me", id=message_id, format="full").execute()
        )

    def get_thread(self, thread_id: str) -> dict[str, Any]:
        return self.service.users().threads().get(userId="me", id=thread_id, format="full").execute()

    def add_label(self, message_id: str, name: str) -> None:
        if name not in KNOWN_LABELS:
            raise ValueError(f"Unknown label {name!r}")
        self.service.users().messages().modify(
            userId="me", id=message_id, body={"addLabelIds": [self.labels[name]]}
        ).execute()

    def is_escalated(self, thread: dict[str, Any]) -> bool:
        label_id = self.labels[ESCALATED_LABEL]
        return any(label_id in m.get("labelIds", []) for m in thread.get("messages", []))

    def send_reply(self, message: Message, body: str) -> Message:
        raw = build_reply(message, body, self.address)
        return (
            self.service.users()
            .messages()
            .send(userId="me", body={"raw": raw, "threadId": message["threadId"]})
            .execute()
        )

    def create_draft(self, message: Message, body: str) -> dict[str, Any]:
        """Save the reply as a Gmail draft in the same thread instead of sending it."""
        raw = build_reply(message, body, self.address)
        return (
            self.service.users()
            .drafts()
            .create(userId="me", body={"message": {"raw": raw, "threadId": message["threadId"]}})
            .execute()
        )


def _build_service(refresh_token: str | None = None) -> Any:
    """Gmail API client for `refresh_token`, or for the .env inbox (GOOGLE_REFRESH_TOKEN) when None."""
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    s = get_settings()
    creds = Credentials(
        token=None,
        refresh_token=refresh_token or s.google_refresh_token,
        client_id=s.google_client_id,
        client_secret=s.google_client_secret,
        token_uri=TOKEN_URI,
        scopes=SCOPES,
    )
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


# ---------------------------------------------------------------- helpers


def get_headers(message: Message) -> dict[str, str]:
    headers = message.get("payload", {}).get("headers", [])
    return {h["name"].lower(): h["value"] for h in headers}


def sender_address(message: Message) -> str:
    return parseaddr(get_headers(message).get("from", ""))[1].lower()


def _decode(data: str) -> str:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", "replace")


def _find_plain(part: dict[str, Any]) -> str | None:
    if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
        return _decode(part["body"]["data"])
    for child in part.get("parts", []) or []:
        found = _find_plain(child)
        if found is not None:
            return found
    return None


def get_body(message: Message) -> str:
    """First text/plain part, falling back to Gmail's snippet."""
    found = _find_plain(message.get("payload", {}))
    return found if found is not None else message.get("snippet", "")


def has_attachments(message: Message) -> bool:
    def walk(part: dict[str, Any]) -> bool:
        if part.get("filename"):
            return True
        return any(walk(p) for p in part.get("parts", []) or [])

    return walk(message.get("payload", {}))


_WROTE = re.compile(r"^On .+wrote:\s*$", re.MULTILINE)


def strip_quoted(text: str) -> str:
    """Cut the quoted history out of a reply."""
    match = _WROTE.search(text)
    if match:
        text = text[: match.start()]
    lines = [line for line in text.splitlines() if not line.lstrip().startswith(">")]
    return "\n".join(lines).strip()


_AUTOMATED_SENDERS = re.compile(r"^(no-?reply|do-?not-?reply|mailer-daemon|postmaster|bounce)", re.I)


def is_automated(message: Message) -> bool:
    """True for bounces, auto-replies and bulk mail. Replying to these causes loops."""
    h = get_headers(message)
    if h.get("auto-submitted", "no").lower() != "no":
        return True
    if h.get("precedence", "").lower() in {"bulk", "junk", "list", "auto_reply"}:
        return True
    if "list-unsubscribe" in h or "list-id" in h:
        return True
    if any(k.startswith("x-autoreply") or k == "x-autorespond" for k in h):
        return True
    return bool(_AUTOMATED_SENDERS.match(sender_address(message)))


def format_thread(thread: dict[str, Any], own_address: str, company_name: str = "Support") -> str:
    """Render a thread oldest first, as the AI sees it."""
    blocks = []
    for m in thread.get("messages", []):
        role = f"{company_name} support" if sender_address(m) == own_address.lower() else "Customer"
        subject = get_headers(m).get("subject", "")
        blocks.append(f"--- {role} ---\nSubject: {subject}\n\n{strip_quoted(get_body(m))}")
    return "\n\n".join(blocks)


def build_reply(message: Message, body: str, own_address: str) -> str:
    """Build a base64url RFC 2822 reply that Gmail threads with the original."""
    h = get_headers(message)
    subject = h.get("subject", "")
    if not subject.lower().startswith("re:"):
        subject = f"Re: {subject}".strip()
    msg = EmailMessage()
    msg["To"] = h.get("reply-to") or h.get("from", "")
    msg["From"] = own_address
    msg["Subject"] = subject
    if original_id := h.get("message-id"):
        msg["In-Reply-To"] = original_id
        msg["References"] = f"{h.get('references', '')} {original_id}".strip()
    msg["Auto-Submitted"] = "auto-replied"
    msg.set_content(body)
    return base64.urlsafe_b64encode(msg.as_bytes()).decode()
