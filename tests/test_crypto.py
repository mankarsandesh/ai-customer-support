import pytest
from cryptography.fernet import Fernet

from app import crypto


def test_round_trip(monkeypatch):
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    secret = crypto.encrypt("1//refresh-token")
    assert secret != "1//refresh-token"
    assert crypto.decrypt(secret) == "1//refresh-token"


def test_missing_key_raises(monkeypatch):
    monkeypatch.delenv("TOKEN_ENCRYPTION_KEY", raising=False)
    with pytest.raises(crypto.MissingKey):
        crypto.encrypt("x")
    with pytest.raises(crypto.MissingKey):
        crypto.decrypt("x")
