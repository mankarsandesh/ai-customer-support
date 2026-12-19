"""The model proposes, code decides.

`decide` runs the classifier and the agent, then applies fixed rules in order.
Anything uncertain goes to a human.
"""

from collections.abc import Callable

from app.ai import agent as agent_mod
from app.ai import classifier as classifier_mod
from app.ai.knowledge import KnowledgeBase
from app.ai.rules import describe, resolve
from app.ai.schemas import AgentReply, Classification, Decision

DEFAULT_ACK = (
    "Thanks for your message. A colleague will look at it and get back to you "
    "within one working day.\n\nWarm regards, the support team"
)

Classify = Callable[[str], Classification]
Draft = Callable[[str, Classification, KnowledgeBase | None], AgentReply]


def decide(
    email: str,
    *,
    has_attachments: bool = False,
    kb: KnowledgeBase | None = None,
    classify: Classify | None = None,
    draft: Draft | None = None,
) -> Decision:
    classify = classify or classifier_mod.classify
    draft = draft or agent_mod.draft

    c = classify(email)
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

    a = draft(email, c, kb)
    if a.action == "escalate":
        return escalate(f"Agent: {a.reasoning}")
    if not a.enough_information:
        return escalate(f"Knowledge base does not answer: {a.reasoning}")

    step = resolve(a.issue)
    if step and not step.customer_facing:
        return escalate(f"Needs team action: {step.name}", describe(step, a.issue))
    if a.promises_an_action:
        return escalate("Reply promises an action")

    return Decision(action="reply", section=c.section, reply=a.reply, reason=a.reasoning)
