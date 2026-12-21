"""Create customer companies. Used by scripts.setup_company (there is no public sign-up)."""

from __future__ import annotations

import secrets

from app import db
from app.auth import EMAIL, hash_password, unique_slug
from app.categories import CATEGORIES
from app.domain import Company


def create_company_with_owner(
    name: str, category: str, support_email: str, owner_email: str
) -> tuple[Company, str]:
    """Create the company (not yet onboarded) and its owner. Returns the company and a temporary password.

    The owner must choose their own password on first login.
    """
    name = name.strip()
    support_email = support_email.strip().lower()
    owner_email = owner_email.strip().lower()
    if len(name) < 2:
        raise ValueError("The company name needs at least 2 characters")
    if category not in CATEGORIES:
        raise ValueError(f"Unknown category {category!r}. Use one of: {', '.join(CATEGORIES)}")
    if not EMAIL.match(support_email):
        raise ValueError(f"The support email {support_email!r} is not a valid address")
    if not EMAIL.match(owner_email):
        raise ValueError(f"The owner email {owner_email!r} is not a valid address")
    if db.email_taken(owner_email):
        raise ValueError(f"{owner_email} already has a login")

    company = db.create_company(unique_slug(name), name, category, support_email, onboarded=False)
    password = secrets.token_urlsafe(12)
    db.create_user(company.id, owner_email, hash_password(password), must_change_password=True)
    return company, password
