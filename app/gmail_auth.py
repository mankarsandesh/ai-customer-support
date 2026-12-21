"""Connect a company's Gmail inbox without a public server ("paste-back" OAuth).

The operator prints a Google consent link. The inbox owner approves it, and Google sends their browser
to http://localhost/?code=..., a page that does not load. They copy that address back to the operator,
who pastes it into scripts.connect_gmail. The code is exchanged for a refresh token, which is checked
against the company's support email and stored encrypted.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
from collections.abc import Callable
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx

from app import crypto, db
from app.config import get_settings
from app.domain import Company
from app.gmail import SCOPES, TOKEN_URI

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
REDIRECT_URI = "http://localhost"


class ConnectError(Exception):
    """Something the operator can act on. The message is shown as is."""


def new_pkce() -> tuple[str, str]:
    """A PKCE verifier and its S256 challenge."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode()).digest()
    return verifier, base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def consent_url(client_id: str, login_hint: str, challenge: str) -> str:
    return AUTH_URL + "?" + urlencode({
        "client_id": client_id,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "login_hint": login_hint,
    })


def extract_code(pasted: str) -> str:
    """The authorization code from the address the browser landed on, or a bare code."""
    text = pasted.strip()
    if "?" in text or "://" in text:
        query = parse_qs(urlsplit(text if "://" in text else f"http://{text}").query)
        if "error" in query:
            raise ConnectError(
                "Access was not granted. Ask the inbox owner to open the link again and click Allow."
            )
        if query.get("code"):
            return query["code"][0]
    elif text and " " not in text:
        return text
    raise ConnectError("No code found. Paste the whole address of the page Google opened after Allow.")


def exchange_code(
    code: str, verifier: str, client_id: str, client_secret: str, http: httpx.Client | None = None
) -> str:
    """Trade the one-time code for a refresh token."""
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "code_verifier": verifier,
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": REDIRECT_URI,
    }
    response = (http or httpx).post(TOKEN_URI, data=data, timeout=30)
    try:
        body = response.json()
    except ValueError:
        body = {}
    if response.status_code != 200:
        reason = body.get("error_description") or body.get("error") or f"HTTP {response.status_code}"
        raise ConnectError(
            f"Google refused the code: {reason}. Codes work once and expire after a few minutes."
        )
    if not body.get("refresh_token"):
        raise ConnectError(
            "Google returned no refresh token. Remove the app's access at "
            "https://myaccount.google.com/permissions and connect again."
        )
    return body["refresh_token"]


def _profile_email(refresh_token: str) -> str:
    from app.gmail import Gmail

    return Gmail(refresh_token=refresh_token).address


def connect(
    company: Company,
    pasted: str,
    verifier: str,
    profile_email: Callable[[str], str] = _profile_email,
    http: httpx.Client | None = None,
) -> str:
    """Finish the connection for `company`. Returns the connected address."""
    s = get_settings()
    token = exchange_code(extract_code(pasted), verifier, s.google_client_id, s.google_client_secret, http)
    email = profile_email(token).strip().lower()
    expected = (company.support_email or "").lower()
    if email != expected:
        raise ConnectError(
            f"Approved as {email}, but this company's support email is {expected}. "
            f"Sign in with {expected} and approve again."
        )
    db.save_gmail_connection(company.id, email, crypto.encrypt(token))
    return email


def is_revoked(exc: Exception) -> bool:
    """True when Google says the stored refresh token no longer works."""
    from google.auth.exceptions import RefreshError

    return isinstance(exc, RefreshError) and "invalid_grant" in str(exc)
