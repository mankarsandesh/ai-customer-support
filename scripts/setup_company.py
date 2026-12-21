"""Create a customer company and its owner login, or list companies.

    docker compose run --rm api python -m scripts.setup_company \
        --name "Kitecraft" --category online-store \
        --support-email support@kitecraft.co.uk --owner owner@kitecraft.co.uk

    docker compose run --rm api python -m scripts.setup_company --list
"""

import argparse

from app.categories import CATEGORIES


def _list() -> int:
    from app import db
    from app.main import inbox_state

    companies = db.list_companies()
    if not companies:
        print("No companies yet.")
    for c in companies:
        inbox = inbox_state(c)
        onboarding = "onboarding finished" if c.onboarded else "onboarding not finished"
        print(f"{c.slug:<24} {c.name:<28} {c.support_email or '-':<32} {inbox['status']:<16} {onboarding}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create a customer company and its owner login.")
    parser.add_argument("--list", action="store_true", help="list companies and their inbox status")
    parser.add_argument("--name", help="company name, as customers know it")
    parser.add_argument("--category", choices=sorted(CATEGORIES))
    parser.add_argument("--support-email", help="the Gmail address customers write to")
    parser.add_argument("--owner", help="email the company owner signs in with")
    args = parser.parse_args(argv)

    if args.list:
        return _list()
    missing = [f"--{n.replace('_', '-')}" for n in ("name", "category", "support_email", "owner")
               if not getattr(args, n)]
    if missing:
        parser.error(f"missing {', '.join(missing)}")

    from app import provisioning

    try:
        company, password = provisioning.create_company_with_owner(
            args.name, args.category, args.support_email, args.owner
        )
    except ValueError as exc:
        print(f"Not created: {exc}")
        return 1

    print(f"Created {company.name} (slug {company.slug}, category {company.category})")
    print(f"Owner login: {args.owner.strip().lower()}")
    print(f"Temporary password: {password}")
    print("The owner chooses their own password and fills in their business details on first login.")
    print()
    print("Next, connect their inbox with the person who can sign in to it:")
    print(f"    docker compose run --rm api python -m scripts.connect_gmail --company {company.slug}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
