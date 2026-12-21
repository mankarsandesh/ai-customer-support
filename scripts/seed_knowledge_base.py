"""Load knowledge_base/ (company.toml + *.md) into one company.

company.toml sets the name, business, tone, escalation rules and topics. Each `## Title`
block of a Markdown file becomes one entry; the file name is the topic. Re-running
updates entries instead of duplicating them.

    uv run python -m scripts.seed_knowledge_base              # company GMAIL_COMPANY_SLUG
    uv run python -m scripts.seed_knowledge_base --company acme
"""

import argparse

from app.ai.knowledge import KB_DIR, load_profile
from app.ai.knowledge import parse_markdown as parse
from app.config import get_settings


def main() -> None:
    from app import db

    parser = argparse.ArgumentParser()
    parser.add_argument("--company", default=get_settings().gmail_company_slug, help="company slug")
    args = parser.parse_args()

    company = db.get_company_by_slug(args.company)
    if company is None:
        raise SystemExit(f"No company with slug {args.company!r}")

    profile = load_profile()
    fields = {k: profile[k] for k in ("name", "business", "tone", "escalation_rules") if k in profile}
    db.update_company(company.id, **fields, sections=dict(profile.get("sections", {})))
    print(f"{args.company}: profile of {profile['name']}")

    total = 0
    for path in sorted(KB_DIR.glob("*.md")):
        entries = parse(path.read_text(encoding="utf-8"))
        for title, content in entries:
            db.upsert_kb_entry(company.id, path.stem, title, content)
        print(f"{path.stem}: {len(entries)} entries")
        total += len(entries)
    print(f"total: {total}")


if __name__ == "__main__":
    main()
