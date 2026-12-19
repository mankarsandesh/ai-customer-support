from app.ai.decide import decide
from app.ai.schemas import AgentReply, Classification, Issue


def cls(**kw):
    base = dict(section="paddle-boards", language="en", needs_human=False, reason="r",
                acknowledgement="A colleague will reply.")
    return Classification(**{**base, **kw})


def reply(**kw):
    base = dict(action="reply", reply="Take the Tide.", reasoning="sizing",
                enough_information=True, promises_an_action=False)
    return AgentReply(**{**base, **kw})


def run(c=None, a=None, **kw):
    calls = []

    def draft(email, classification, kb):
        calls.append(email)
        return a or reply()

    d = decide("email", classify=lambda e: c or cls(), draft=draft, **kw)
    return d, calls


def test_plain_question_gets_reply():
    d, _ = run()
    assert d.action == "reply"
    assert d.reply == "Take the Tide."


def test_attachments_escalate_before_any_drafting():
    d, calls = run(has_attachments=True)
    assert d.action == "escalate"
    assert d.reply == "A colleague will reply."
    assert calls == []


def test_classifier_needs_human_skips_agent():
    d, calls = run(c=cls(needs_human=True, reason="refund"))
    assert d.action == "escalate" and "refund" in d.reason
    assert calls == []


def test_agent_escalation():
    d, _ = run(a=reply(action="escalate"))
    assert d.action == "escalate"


def test_not_enough_information_escalates():
    d, _ = run(a=reply(enough_information=False))
    assert d.action == "escalate"


def test_team_step_escalates_with_proposed_action():
    issue = Issue(product="shelving", problem="missing-hardware", order_number="111")
    d, _ = run(a=reply(issue=issue))
    assert d.action == "escalate"
    assert d.proposed_action == "Ship a hardware kit (order 111)"


def test_customer_facing_step_is_sent():
    issue = Issue(product="paddle-board", problem="slow-leak")
    d, _ = run(a=reply(issue=issue, reply="Please do the valve check."))
    assert d.action == "reply"


def test_promise_escalates():
    d, _ = run(a=reply(promises_an_action=True))
    assert d.action == "escalate"


def test_empty_acknowledgement_uses_default():
    d, _ = run(c=cls(needs_human=True, acknowledgement=" "))
    assert "colleague" in d.reply
