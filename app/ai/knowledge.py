"""Knowledge base sources the agent can read.

Production reads the company's rows in Supabase (dashboard edits apply on the next email).
Tests and offline evals read Markdown files.
"""

import tomllib
from pathlib import Path
from typing import Protocol

from app.domain import Company

KB_DIR = Path(__file__).resolve().parents[2] / "knowledge_base"


class KnowledgeBase(Protocol):
    def list_sections(self) -> list[str]: ...
    def get_section(self, section: str) -> list[tuple[str, str]]: ...


def parse_markdown(text: str) -> list[tuple[str, str]]:
    """Split a Markdown file into (title, content) pairs, one per `## ` heading."""
    entries = []
    for chunk in ("\n" + text).split("\n## ")[1:]:
        title, _, content = chunk.partition("\n")
        entries.append((title.strip(), content.strip()))
    return entries


def load_profile(directory: Path = KB_DIR) -> dict:
    """Read `company.toml`: name, business, tone, escalation_rules and [sections]."""
    return tomllib.loads((directory / "company.toml").read_text(encoding="utf-8"))


def file_company(directory: Path = KB_DIR) -> Company:
    """The company described by a knowledge base folder, for evals and tests."""
    p = load_profile(directory)
    return Company(
        id=0, slug="file", name=p["name"], business=p.get("business", ""), tone=p.get("tone", ""),
        escalation_rules=p.get("escalation_rules", ""), sections=dict(p.get("sections", {})),
    )


class DbKnowledgeBase:
    def __init__(self, company_id: int) -> None:
        self.company_id = company_id

    def list_sections(self) -> list[str]:
        from app import db

        return db.list_sections(self.company_id)

    def get_section(self, section: str) -> list[tuple[str, str]]:
        from app import db

        return [(r["title"], r["content"]) for r in db.get_section(self.company_id, section)]


class FileKnowledgeBase:
    def __init__(self, directory: Path = KB_DIR) -> None:
        self.directory = directory

    def list_sections(self) -> list[str]:
        return sorted(p.stem for p in self.directory.glob("*.md"))

    def get_section(self, section: str) -> list[tuple[str, str]]:
        path = self.directory / f"{section}.md"
        if section not in self.list_sections():
            return []
        return parse_markdown(path.read_text(encoding="utf-8"))
