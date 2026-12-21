"""Types shared by the database, the AI and the API."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Company:
    id: int
    slug: str
    name: str
    business: str = ""
    tone: str = ""
    escalation_rules: str = ""
    # Topics customers write about, slug -> what belongs in it.
    sections: dict[str, str] = field(default_factory=dict)
    category: str = "other"
    support_email: str | None = None
    # False until the company finishes first-login onboarding.
    onboarded: bool = True

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> Company:
        return cls(
            id=row["id"], slug=row["slug"], name=row["name"], business=row["business"],
            tone=row["tone"], escalation_rules=row["escalation_rules"],
            sections=dict(row["sections"] or {}), category=row["category"],
            support_email=row["support_email"], onboarded=row["onboarded_at"] is not None,
        )

    def public(self) -> dict[str, Any]:
        return {
            "slug": self.slug, "name": self.name, "business": self.business, "tone": self.tone,
            "escalation_rules": self.escalation_rules, "sections": self.sections,
            "category": self.category, "support_email": self.support_email, "onboarded": self.onboarded,
        }


@dataclass(frozen=True)
class User:
    id: int
    company_id: int
    email: str
