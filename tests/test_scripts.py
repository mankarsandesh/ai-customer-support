"""Operator commands: setup_company and connect_gmail (real Postgres, TEST_DATABASE_URL)."""

import pytest
from cryptography.fernet import Fernet

from app import db, gmail_auth
from app.config import get_settings
from scripts import connect_gmail, create_user, setup_company

KITECRAFT = ["--name", "Kitecraft", "--category", "online-store",
             "--support-email", "support@kc.test", "--owner", "owner@kc.test"]


@pytest.fixture
def google_env(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "cid")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "secret")
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    get_settings.cache_clear()


def test_setup_company_creates_and_prints_next_step(pg, capsys):
    assert setup_company.main(KITECRAFT) == 0
    out = capsys.readouterr().out
    assert "Temporary password:" in out
    assert "python -m scripts.connect_gmail --company kitecraft" in out
    company = db.get_company_by_slug("kitecraft")
    assert company.support_email == "support@kc.test" and company.onboarded is False
    assert db.must_change_password(db.get_user_by_email("owner@kc.test")["id"]) is True


def test_setup_company_rejects_bad_category(pg):
    bad = KITECRAFT.copy()
    bad[bad.index("online-store")] = "boats"
    with pytest.raises(SystemExit) as exc:
        setup_company.main(bad)
    assert exc.value.code == 2


def test_setup_company_reports_taken_owner(pg, capsys):
    setup_company.main(KITECRAFT)
    assert setup_company.main(KITECRAFT) == 1
    assert "already has a login" in capsys.readouterr().out


def test_setup_company_list(pg, capsys):
    setup_company.main(KITECRAFT)
    capsys.readouterr()
    assert setup_company.main(["--list"]) == 0
    row = next(line for line in capsys.readouterr().out.splitlines() if "kitecraft" in line)
    assert "support@kc.test" in row and "waiting" in row and "onboarding not finished" in row


def test_connect_gmail_flow(pg, google_env, monkeypatch, capsys):
    setup_company.main(KITECRAFT)
    seen = {}

    def fake_connect(company, pasted, verifier):
        seen.update(company=company.slug, pasted=pasted, verifier=verifier)
        return "support@kc.test"

    monkeypatch.setattr(gmail_auth, "connect", fake_connect)
    code = connect_gmail.main(["--company", "kitecraft"], input_fn=lambda _: "http://localhost/?code=4/x")
    out = capsys.readouterr().out
    assert code == 0 and "Connected support@kc.test to Kitecraft" in out
    assert "https://accounts.google.com/o/oauth2/v2/auth?" in out and "login_hint=support%40kc.test" in out
    assert seen["company"] == "kitecraft" and seen["verifier"]
    assert seen["pasted"] == "http://localhost/?code=4/x"


def test_connect_gmail_reports_connect_errors(pg, google_env, monkeypatch, capsys):
    setup_company.main(KITECRAFT)

    def refuse(*a):
        raise gmail_auth.ConnectError("Approved as me@gmail.test")

    monkeypatch.setattr(gmail_auth, "connect", refuse)
    assert connect_gmail.main(["--company", "kitecraft"], input_fn=lambda _: "x") == 1
    assert "Approved as me@gmail.test" in capsys.readouterr().out


def test_connect_gmail_unknown_company(pg, google_env, capsys):
    assert connect_gmail.main(["--company", "nope"], input_fn=lambda _: "") == 1
    assert "No company" in capsys.readouterr().out


def test_connect_gmail_names_missing_settings(pg, monkeypatch, capsys):
    setup_company.main(KITECRAFT)
    assert connect_gmail.main(["--company", "kitecraft"], input_fn=lambda _: "") == 1
    out = capsys.readouterr().out
    assert "GOOGLE_CLIENT_ID" in out and "TOKEN_ENCRYPTION_KEY" in out


def test_connect_gmail_sets_missing_support_email(pg, google_env, monkeypatch, capsys):
    monkeypatch.setattr(gmail_auth, "connect", lambda company, *a: company.support_email)
    assert connect_gmail.main(["--company", "default"], input_fn=lambda _: "x") == 1
    assert "--support-email" in capsys.readouterr().out
    args = ["--company", "default", "--support-email", "Help@Mine.test"]
    assert connect_gmail.main(args, input_fn=lambda _: "x") == 0
    assert db.get_company_by_slug("default").support_email == "help@mine.test"


def test_connect_gmail_disconnect(pg, google_env, capsys):
    setup_company.main(KITECRAFT)
    company = db.get_company_by_slug("kitecraft")
    db.save_gmail_connection(company.id, "support@kc.test", "cipher")
    assert connect_gmail.main(["--company", "kitecraft", "--disconnect"]) == 0
    assert db.get_gmail_connection(company.id) is None


def test_create_user_reset_forces_password_change(pg, monkeypatch, capsys):
    setup_company.main(KITECRAFT)
    user_id = db.get_user_by_email("owner@kc.test")["id"]
    db.set_password(user_id, "x")
    monkeypatch.setattr("sys.argv", ["create_user", "owner@kc.test", "--company", "kitecraft"])
    create_user.main()
    assert db.must_change_password(user_id) is True
