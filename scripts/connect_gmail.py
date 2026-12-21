"""Connect (or disconnect) a company's Gmail support inbox.

    docker compose run --rm api python -m scripts.connect_gmail --company kitecraft
    docker compose run --rm api python -m scripts.connect_gmail --company kitecraft --disconnect

Running it again replaces the connection, which is how you reconnect an inbox.
"""

import argparse
from collections.abc import Callable

from app import gmail_auth
from app.auth import EMAIL
from app.config import get_settings


def main(argv: list[str] | None = None, input_fn: Callable[[str], str] = input) -> int:
    from app import db

    parser = argparse.ArgumentParser(description="Connect a company's Gmail support inbox.")
    parser.add_argument("--company", required=True, help="company slug (see setup_company --list)")
    parser.add_argument("--disconnect", action="store_true", help="remove the stored connection")
    parser.add_argument("--support-email", help="set the support address first, if the company has none")
    args = parser.parse_args(argv)

    company = db.get_company_by_slug(args.company)
    if company is None:
        print(f"No company with slug {args.company!r}. See: python -m scripts.setup_company --list")
        return 1

    if args.disconnect:
        removed = db.delete_gmail_connection(company.id)
        print(f"Disconnected {company.name}'s inbox." if removed
              else f"{company.name} had no connected inbox.")
        return 0

    s = get_settings()
    missing = [name for name, value in (("GOOGLE_CLIENT_ID", s.google_client_id),
                                        ("GOOGLE_CLIENT_SECRET", s.google_client_secret),
                                        ("TOKEN_ENCRYPTION_KEY", s.token_encryption_key)) if not value]
    if missing:
        print(f"Set {', '.join(missing)} in .env first (see README, 'Set up a customer company').")
        return 1

    if args.support_email:
        email = args.support_email.strip().lower()
        if not EMAIL.match(email):
            print(f"{args.support_email!r} is not a valid email address.")
            return 1
        company = db.set_support_email(company.id, email)
    if not company.support_email:
        print(f"{company.name} has no support email. Run again with --support-email you@example.com")
        return 1

    verifier, challenge = gmail_auth.new_pkce()
    url = gmail_auth.consent_url(s.google_client_id, company.support_email, challenge)
    print(f"Connecting {company.support_email} for {company.name}.\n")
    print("1. Send this link to whoever signs in to that inbox (or open it together):\n")
    print(f"   {url}\n")
    print(f"2. They sign in as {company.support_email} and click Allow.")
    print("3. Their browser then opens a page that does not load (http://localhost/?code=...).")
    print("   That is expected. They copy the whole address from the address bar and send it to you.")
    print("   The code expires after a few minutes and works once.\n")
    pasted = input_fn("4. Paste the address here: ")

    try:
        email = gmail_auth.connect(company, pasted, verifier)
    except gmail_auth.ConnectError as exc:
        print(f"\nNot connected: {exc}")
        return 1
    print(f"\nConnected {email} to {company.name}. The poller picks it up on its next run.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
