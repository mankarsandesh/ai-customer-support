"""Structured outputs. The models fill these; Python code makes the decision."""

from typing import Literal

from pydantic import BaseModel, Field

Action = Literal["reply", "escalate"]
OTHER = "other"


class Classification(BaseModel):
    section: str = Field(description="The topic the email is about, one of the listed topics.")
    language: str = Field(description="ISO 639-1 code of the customer's language, e.g. 'en'.")
    needs_human: bool = Field(description="True when any escalation rule applies.")
    reason: str = Field(description="One sentence explaining the classification.")
    acknowledgement: str = Field(
        description=(
            "A short, friendly note in the customer's language saying a colleague will "
            "look at their message within one working day. Promise nothing else."
        )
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
    needs_team_action: bool = Field(
        default=False,
        description=(
            "True when, by the knowledge base, the team must do something the reply cannot: "
            "ship a part, replace or exchange an item, issue a refund, check an order."
        ),
    )
    proposed_action: str | None = Field(
        default=None,
        description="When needs_team_action is true: the next step for the team, e.g. 'Ship a pump'.",
    )
    order_number: str | None = Field(default=None, description="The order number, if the customer gave one.")


class Decision(BaseModel):
    action: Action
    section: str
    reply: str = Field(description="What is sent to the customer: answer or acknowledgement.")
    reason: str
    proposed_action: str | None = Field(
        default=None, description="Suggested next step for a colleague, e.g. 'Ship pump'."
    )
