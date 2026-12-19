"""Knowledge base sources the agent can read.

Production reads Supabase (edits from the dashboard apply on the next email).
Tests and offline evals can read the Markdown files directly.
"""

from pathlib import Path
from typing import Protocol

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


class DbKnowledgeBase:
    def list_sections(self) -> list[str]:
        from app import db

        return db.list_sections()

    def get_section(self, section: str) -> list[tuple[str, str]]:
        from app import db

        return [(r["title"], r["content"]) for r in db.get_section(section)]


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
