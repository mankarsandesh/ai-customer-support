"""The model proposes, code decides.

`decide` runs the classifier and the agent, then applies fixed rules in order.
Anything uncertain goes to a human.
"""

from collections.abc import Callable

from app.ai import agent as agent_mod
from app.ai import classifier as classifier_mod
from app.ai.context import CompanyContext
from app.ai.schemas import AgentReply, Classification, Decision

DEFAULT_ACK = (
    "Thanks for your message. A colleague will look at it and get back to you "
    "within one working day.\n\nWarm regards, the support team"
)

Classify = Callable[[str, CompanyContext], Classification]
Draft = Callable[[str, Classification, CompanyContext], AgentReply]


def decide(
    email: str,
    ctx: CompanyContext,
    *,
    has_attachments: bool = False,
    classify: Classify | None = None,
    draft: Draft | None = None,
) -> Decision:
    classify = classify or classifier_mod.classify
    draft = draft or agent_mod.draft

    c = classify(email, ctx)
    ack = c.acknowledgement.strip() or DEFAULT_ACK

    def escalate(reason: str, proposed: str | None = None) -> Decision:
        return Decision(
            action="escalate", section=c.section, reply=ack, reason=reason,
            proposed_action=proposed,
        )

    if has_attachments:
        return escalate("Email has attachments")
    if c.needs_human:
        return escalate(f"Classifier: {c.reason}")

    a = draft(email, c, ctx)
    if a.action == "escalate":
        return escalate(f"Agent: {a.reasoning}")
    if not a.enough_information:
        return escalate(f"Knowledge base does not answer: {a.reasoning}")
    if a.needs_team_action:
        proposed = a.proposed_action or "Review the request"
        if a.order_number:
            proposed = f"{proposed} (order {a.order_number})"
        return escalate(f"Needs team action: {a.reasoning}", proposed)
    if a.promises_an_action:
        return escalate("Reply promises an action")

    return Decision(action="reply", section=c.section, reply=a.reply, reason=a.reasoning)
