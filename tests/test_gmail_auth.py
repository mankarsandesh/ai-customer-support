"""Paste-back Gmail OAuth. No network: Google's token endpoint is an httpx MockTransport."""

import base64
import hashlib
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from cryptography.fernet import Fernet
from google.auth.exceptions import RefreshError

from app import crypto, gmail_auth
from app.config import get_settings
from app.domain import Company

COMPANY = Company(id=7, slug="kc", name="Kitecraft", support_email="support@kc.test")


@pytest.fixture(autouse=True)
def google_env(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "cid.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "secret")
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    get_settings.cache_clear()


def token_endpoint(status=200, body=None, seen=None):
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.update(parse_qs(request.content.decode()))
        return httpx.Response(status, json=body if body is not None else {"refresh_token": "1//refresh"})

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_consent_url_has_required_params():
    q = parse_qs(urlparse(gmail_auth.consent_url("cid", "support@kc.test", "chal")).query)
    assert q["client_id"] == ["cid"]
    assert q["redirect_uri"] == ["http://localhost"]
    assert q["response_type"] == ["code"]
    assert q["scope"] == ["https://www.googleapis.com/auth/gmail.modify"]
    assert q["access_type"] == ["offline"] and q["prompt"] == ["consent"]
    assert q["code_challenge"] == ["chal"] and q["code_challenge_method"] == ["S256"]
    assert q["login_hint"] == ["support@kc.test"]


def test_pkce_challenge_matches_verifier():
    verifier, challenge = gmail_auth.new_pkce()
    assert 43 <= len(verifier) <= 128
    expected = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    assert challenge == expected


@pytest.mark.parametrize(
    "pasted, code",
    [
        ("  http://localhost/?code=4/abc&scope=x  ", "4/abc"),
        ("http://localhost/?code=4%2Fabc&scope=x", "4/abc"),
        ("localhost/?code=4/abc", "4/abc"),
        ("4/abc", "4/abc"),
    ],
)
def test_extract_code(pasted, code):
    assert gmail_auth.extract_code(pasted) == code


def test_extract_code_access_denied():
    with pytest.raises(gmail_auth.ConnectError, match="Access was not granted"):
        gmail_auth.extract_code("http://localhost/?error=access_denied")


@pytest.mark.parametrize("pasted", ["http://localhost/", "", "   "])
def test_extract_code_nothing_found(pasted):
    with pytest.raises(gmail_auth.ConnectError, match="No code found"):
        gmail_auth.extract_code(pasted)


def test_exchange_returns_refresh_token():
    seen = {}
    token = gmail_auth.exchange_code("4/abc", "verifier", "cid", "secret", http=token_endpoint(seen=seen))
    assert token == "1//refresh"
    assert seen["grant_type"] == ["authorization_code"] and seen["code_verifier"] == ["verifier"]
    assert seen["redirect_uri"] == ["http://localhost"] and seen["code"] == ["4/abc"]


def test_exchange_error_is_readable():
    http = token_endpoint(400, {"error": "invalid_grant", "error_description": "Bad Request"})
    with pytest.raises(gmail_auth.ConnectError, match="Bad Request"):
        gmail_auth.exchange_code("4/abc", "v", "cid", "secret", http=http)


def test_exchange_without_refresh_token_is_refused():
    with pytest.raises(gmail_auth.ConnectError, match="no refresh token"):
        http = token_endpoint(body={"access_token": "a"})
        gmail_auth.exchange_code("4/abc", "v", "cid", "secret", http=http)


def test_connect_refuses_other_account(monkeypatch):
    saved = []
    monkeypatch.setattr("app.db.save_gmail_connection", lambda *a: saved.append(a))
    with pytest.raises(gmail_auth.ConnectError, match="Approved as me@gmail.test.*support@kc.test"):
        gmail_auth.connect(COMPANY, "http://localhost/?code=4/abc", "v",
                           profile_email=lambda token: "me@gmail.test", http=token_endpoint())
    assert saved == []


def test_connect_saves_encrypted_token(monkeypatch):
    saved = []
    monkeypatch.setattr("app.db.save_gmail_connection", lambda *a: saved.append(a))
    email = gmail_auth.connect(COMPANY, "4/abc", "v", profile_email=lambda token: "Support@KC.test",
                               http=token_endpoint())
    assert email == "support@kc.test"
    (company_id, saved_email, cipher), = saved
    assert (company_id, saved_email) == (7, "support@kc.test")
    assert cipher != "1//refresh" and crypto.decrypt(cipher) == "1//refresh"


def test_is_revoked():
    assert gmail_auth.is_revoked(RefreshError("invalid_grant: Token has been expired or revoked."))
    assert not gmail_auth.is_revoked(RefreshError("temporarily_unavailable"))
    assert not gmail_auth.is_revoked(ValueError("invalid_grant"))
