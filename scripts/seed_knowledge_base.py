"""Load knowledge_base/*.md into the knowledge_base table.

Each `## Title` block becomes one row; the file name is the section.
Re-running updates rows instead of duplicating them.

    uv run python -m scripts.seed_knowledge_base
"""

from app.ai.knowledge import KB_DIR
from app.ai.knowledge import parse_markdown as parse


def main() -> None:
    from app import db

    total = 0
    for path in sorted(KB_DIR.glob("*.md")):
        entries = parse(path.read_text(encoding="utf-8"))
        for title, content in entries:
            db.upsert_kb_entry(path.stem, title, content)
        print(f"{path.stem}: {len(entries)} entries")
        total += len(entries)
    print(f"total: {total}")


if __name__ == "__main__":
    main()
