"""Create a dashboard login for an existing company, or reset its password.

New companies are created with scripts.setup_company. Use this to add a colleague to a company,
or to reset someone's password. Either way the person chooses their own password on next sign-in.

    uv run python -m scripts.create_user you@example.com
    uv run python -m scripts.create_user colleague@example.com --company acme
"""

import argparse
import secrets

from app.auth import hash_password
from app.config import get_settings


def main() -> None:
    from app import db

    parser = argparse.ArgumentParser()
    parser.add_argument("email")
    parser.add_argument("--company", default=get_settings().gmail_company_slug, help="company slug")
    args = parser.parse_args()

    company = db.get_company_by_slug(args.company)
    if company is None:
        raise SystemExit(f"No company with slug {args.company!r}")

    password = secrets.token_urlsafe(12)
    existing = db.get_user_by_email(args.email)
    if existing:
        if existing["company_id"] != company.id:
            raise SystemExit(f"{args.email} already belongs to another company")
        db.set_password(existing["id"], hash_password(password), must_change_password=True)
        print(f"Password reset for {args.email} ({company.name})")
    else:
        db.create_user(company.id, args.email.strip().lower(), hash_password(password),
                       must_change_password=True)
        print(f"Created {args.email} for {company.name}")
    print(f"Temporary password: {password}")


if __name__ == "__main__":
    main()
