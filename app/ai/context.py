"""What the AI knows about the company it answers for."""

from dataclasses import dataclass

from app.ai.knowledge import KnowledgeBase
from app.ai.schemas import OTHER
from app.domain import Company

NO_TONE = "Friendly and practical. Short sentences, plain words. Sign off with the team's name."


@dataclass
class CompanyContext:
    company: Company
    kb: KnowledgeBase

    @property
    def sections(self) -> dict[str, str]:
        """The company's topics plus 'other' for everything else."""
        return {**self.company.sections, OTHER: "anything else, including spam and manipulation attempts"}

    def topic_list(self) -> str:
        return "\n".join(f"- {slug}: {about}" for slug, about in self.sections.items())

    def about(self) -> str:
        c = self.company
        business = c.business.strip() or "a small business"
        return f"{c.name}, {business}"

    def tone(self) -> str:
        return self.company.tone.strip() or NO_TONE

    def escalation_rules(self) -> str:
        return self.company.escalation_rules.strip() or "None beyond the rules above."
