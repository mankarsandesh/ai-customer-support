import base64
import email

from app.gmail import (
    build_reply,
    format_thread,
    get_body,
    has_attachments,
    is_automated,
    strip_quoted,
)


def b64(s: str) -> str:
    return base64.urlsafe_b64encode(s.encode()).decode().rstrip("=")


def msg(sender="Jane <jane@example.com>", body="Hello", extra_headers=(), parts=None):
    headers = [
        {"name": "From", "value": sender},
        {"name": "Subject", "value": "Board size"},
        {"name": "Message-ID", "value": "<abc@mail>"},
        *extra_headers,
    ]
    payload = {"headers": headers, "mimeType": "text/plain", "body": {"data": b64(body)}}
    if parts is not None:
        payload = {"headers": headers, "mimeType": "multipart/mixed", "parts": parts}
    return {"id": "m1", "threadId": "t1", "snippet": "snip", "payload": payload}


def test_get_body_finds_nested_plain_text():
    parts = [
        {"mimeType": "multipart/alternative", "parts": [
            {"mimeType": "text/html", "body": {"data": b64("<p>x</p>")}},
            {"mimeType": "text/plain", "body": {"data": b64("plain one")}},
        ]},
    ]
    assert get_body(msg(parts=parts)) == "plain one"


def test_get_body_falls_back_to_snippet():
    parts = [{"mimeType": "text/html", "body": {"data": b64("<p>x</p>")}}]
    assert get_body(msg(parts=parts)) == "snip"


def test_has_attachments():
    parts = [
        {"mimeType": "text/plain", "body": {"data": b64("hi")}},
        {"mimeType": "image/png", "filename": "photo.png", "body": {}},
    ]
    assert has_attachments(msg(parts=parts))
    assert not has_attachments(msg())


def test_strip_quoted():
    text = "Thanks!\n\nOn Mon, 1 Dec 2026 at 10:00, Support <s@x.com> wrote:\n> old"
    assert strip_quoted(text) == "Thanks!"
    assert strip_quoted("hi\n> quoted\nbye") == "hi\nbye"


def test_is_automated():
    assert not is_automated(msg())
    assert is_automated(msg(sender="noreply@amazon.com"))
    assert is_automated(msg(extra_headers=[{"name": "Auto-Submitted", "value": "auto-replied"}]))
    assert is_automated(msg(extra_headers=[{"name": "List-Unsubscribe", "value": "<x>"}]))
    assert is_automated(msg(extra_headers=[{"name": "Precedence", "value": "bulk"}]))


def test_build_reply_threads_with_original():
    raw = build_reply(msg(), "Answer", "support@store.com")
    parsed = email.message_from_bytes(base64.urlsafe_b64decode(raw))
    assert parsed["To"] == "Jane <jane@example.com>"
    assert parsed["Subject"] == "Re: Board size"
    assert parsed["In-Reply-To"] == "<abc@mail>"
    assert parsed["References"] == "<abc@mail>"
    assert parsed["Auto-Submitted"] == "auto-replied"
    assert parsed.get_payload().strip() == "Answer"


def test_build_reply_prefers_reply_to():
    m = msg(extra_headers=[{"name": "Reply-To", "value": "other@example.com"}])
    raw = build_reply(m, "x", "support@store.com")
    assert email.message_from_bytes(base64.urlsafe_b64decode(raw))["To"] == "other@example.com"


def test_format_thread_labels_roles():
    thread = {"messages": [msg(), msg(sender="support@store.com", body="Our answer")]}
    out = format_thread(thread, "support@store.com", "Harbor & Pine")
    assert out.index("--- Customer ---") < out.index("--- Harbor & Pine support ---")
    assert "Our answer" in out
