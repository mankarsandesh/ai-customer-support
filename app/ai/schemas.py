"""Structured outputs. The models fill these; Python code makes the decision."""

from typing import Literal

from pydantic import BaseModel, Field

Section = Literal["paddle-boards", "shelving", "returns-and-warranty", "shipping", "other"]
Action = Literal["reply", "escalate"]

Product = Literal["paddle-board", "shelving", "none"]
Problem = Literal[
    "none",
    "missing-accessory",
    "slow-leak",
    "seam-split",
    "missing-hardware",
    "wrong-finish",
    "damaged-frame",
    "damaged-panels",
    "other",
]


class Classification(BaseModel):
    section: Section = Field(description="Knowledge base section the email is about.")
    language: str = Field(description="ISO 639-1 code of the customer's language, e.g. 'en'.")
    needs_human: bool = Field(description="True when any escalation rule applies.")
    reason: str = Field(description="One sentence explaining the classification.")
    acknowledgement: str = Field(
        description=(
            "A short, friendly note in the customer's language saying a colleague will "
            "look at their message within one working day. Promise nothing else."
        )
    )


class Issue(BaseModel):
    product: Product = "none"
    problem: Problem = "none"
    order_number: str | None = None
    days_since_delivery: int | None = Field(
        default=None, description="Days between delivery and the email, if the customer said."
    )
    valve_checked: bool = Field(
        default=False, description="True if the customer already did the valve check."
    )
    part_numbers: list[str] = Field(
        default_factory=list, description="Damaged shelving panel part numbers, e.g. S-03."
    )


class AgentReply(BaseModel):
    action: Action
    reply: str = Field(description="The full email reply to the customer, signed off.")
    reasoning: str = Field(description="Why this reply or escalation, for the support team.")
    enough_information: bool = Field(
        description="True only if the knowledge base fully answers the customer's question."
    )
    promises_an_action: bool = Field(
        description="True if the reply promises a refund, shipment, replacement, date or call."
    )
    issue: Issue = Field(default_factory=Issue)


class Decision(BaseModel):
    action: Action
    section: Section
    reply: str = Field(description="What is sent to the customer: answer or acknowledgement.")
    reason: str
    proposed_action: str | None = Field(
        default=None, description="Suggested next step for a colleague, e.g. 'Ship pump'."
    )
