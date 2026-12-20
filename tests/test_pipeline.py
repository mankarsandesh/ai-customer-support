import pytest

from app import pipeline
from app.ai.schemas import Decision
from app.domain import Company
from tests.test_gmail import msg


class FakeGmail:
    address = "support@store.com"

    def __init__(self, message, escalated=False):
        self.message = message
        self.escalated = escalated
        self.labels_added: list[tuple[str, str]] = []
        self.sent: list[str] = []
        self.drafts: list[str] = []

    def get_message(self, _id):
        return self.message

    def get_thread(self, _id):
        return {"messages": [self.message]}

    def is_escalated(self, _thread):
        return self.escalated

    def add_label(self, message_id, name):
        self.labels_added.append((message_id, name))

    def send_reply(self, _m, body):
        self.sent.append(body)
        return {"id": "out1"}

    def create_draft(self, _m, body):
        self.drafts.append(body)
        return {"id": "d1"}


class FakeDb:
    def __init__(self, claim=1):
        self.claim = claim
        self.calls: list[tuple] = []
        self.attempts = 0

    def start_event(self, company_id, mid):
        assert company_id == COMPANY.id
        return self.claim

    def finish_event(self, company_id, mid, status, result=None):
        self.calls.append(("finish", status, result))

    def fail_event(self, company_id, mid, error):
        self.attempts += 1
        self.calls.append(("fail", error))
        return self.attempts

    def upsert_ticket(self, *a):
        return 7

    def add_message(self, *a):
        self.calls.append(("message",) + a)

    def update_ticket(self, company_id, ticket_id, **kw):
        self.calls.append(("ticket", kw))


@pytest.fixture
def fake_db(monkeypatch):
    d = FakeDb()
    monkeypatch.setattr(pipeline, "db", d)
    return d


COMPANY = Company(id=3, slug="default", name="Harbor & Pine", sections={"shipping": "delivery"})


def decision(action="reply", **kw):
    return lambda email, ctx, **_: Decision(
        action=action, section="shipping", reply="Hello there", reason="r", **kw
    )


def test_reply_is_drafted_when_sending_disabled(fake_db):
    g = FakeGmail(msg())
    assert pipeline.handle_message(g, "m1", COMPANY, decide=decision()) == "processed"
    assert g.drafts == ["Hello there"] and g.sent == []
    assert ("m1", "ai-processed") in g.labels_added
    assert ("ticket", {"status": "answered", "category": "shipping"}) in fake_db.calls


def test_reply_is_sent_when_enabled(fake_db, monkeypatch):
    monkeypatch.setenv("SEND_REPLIES", "true")
    g = FakeGmail(msg())
    pipeline.handle_message(g, "m1", COMPANY, decide=decision())
    assert g.sent == ["Hello there"]


def test_escalation_labels_thread(fake_db):
    g = FakeGmail(msg())
    pipeline.handle_message(g, "m1", COMPANY, decide=decision("escalate", proposed_action="Ship pump"))
    assert ("m1", "needs-human") in g.labels_added
    assert ("ticket", {"status": "escalated", "category": "shipping",
                       "proposed_action": "Ship pump"}) in fake_db.calls


@pytest.mark.parametrize(
    "message",
    [
        msg(sender="support@store.com"),
        msg(sender="no-reply@amazon.com"),
    ],
)
def test_own_and_automated_mail_is_skipped(fake_db, message):
    g = FakeGmail(message)
    called = []
    status = pipeline.handle_message(g, "m1", COMPANY, decide=lambda *a, **k: called.append(1))
    assert status == "skipped" and called == []
    assert g.sent == g.drafts == []


def test_escalated_thread_is_left_to_humans(fake_db):
    g = FakeGmail(msg(), escalated=True)
    called = []
    assert pipeline.handle_message(g, "m1", COMPANY, decide=lambda *a, **k: called.append(1)) == "skipped"
    assert called == []


def test_duplicate_is_not_processed_again(fake_db):
    fake_db.claim = None
    g = FakeGmail(msg())
    assert pipeline.handle_message(g, "m1", COMPANY, decide=decision()) == "duplicate"
    assert g.drafts == []


def test_failures_retry_then_stop(fake_db):
    g = FakeGmail(msg())

    def boom(*a, **k):
        raise RuntimeError("model down")

    assert pipeline.handle_message(g, "m1", COMPANY, decide=boom) == "failed"
    assert g.labels_added == []  # retried on the next poll
    pipeline.handle_message(g, "m1", COMPANY, decide=boom)
    pipeline.handle_message(g, "m1", COMPANY, decide=boom)
    assert g.labels_added == [("m1", "ai-processed")]  # gave up after 3
