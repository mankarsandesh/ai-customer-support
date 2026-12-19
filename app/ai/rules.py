"""Replacement rules. Plain Python, so the outcome never depends on the model."""

from dataclasses import dataclass

from app.ai.schemas import Issue

NEW_BOARD_WITHIN_DAYS = 30
MAX_PANELS_TO_SHIP = 2


@dataclass(frozen=True)
class Step:
    name: str
    customer_facing: bool  # True: the reply itself is the next step.
    proposed_action: str | None = None


def resolve(issue: Issue) -> Step | None:
    """Return the next step for a reported problem, or None if there is no problem."""
    step = _resolve(issue)
    if step and not step.customer_facing and step.name != "escalate" and not issue.order_number:
        return Step("ask-details", True)
    return step


def _resolve(issue: Issue) -> Step | None:
    if issue.problem == "none":
        return None

    if issue.product == "paddle-board":
        if issue.problem == "missing-accessory":
            return Step("ship-part", False, "Ship the missing accessory")
        if issue.problem == "slow-leak":
            if not issue.valve_checked:
                return Step("valve-check", True)
            if issue.days_since_delivery is None:
                return Step("ask-details", True)
            if issue.days_since_delivery <= NEW_BOARD_WITHIN_DAYS:
                return Step("new-board", False, "Send a new board")
            return Step("patch-kit", False, "Send a patch kit")

    if issue.product == "shelving":
        if issue.problem == "missing-hardware":
            return Step("hardware-kit", False, "Ship a hardware kit")
        if issue.problem == "wrong-finish":
            return Step("exchange", False, "Exchange for the correct finish")
        if issue.problem == "damaged-frame":
            return Step("full-replacement", False, "Send a full replacement unit")
        if issue.problem == "damaged-panels":
            if not issue.part_numbers:
                return Step("ask-details", True)
            if len(issue.part_numbers) <= MAX_PANELS_TO_SHIP:
                parts = ", ".join(issue.part_numbers)
                return Step("ship-panels", False, f"Ship panels {parts}")
            return Step("full-replacement", False, "Send a full replacement unit")

    return Step("escalate", False, f"Review {issue.product} {issue.problem}")


def describe(step: Step, issue: Issue) -> str:
    """Proposed action text for the support team."""
    action = step.proposed_action or step.name
    return f"{action} (order {issue.order_number})" if issue.order_number else action
