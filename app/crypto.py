"""Encrypt secrets (Gmail refresh tokens) before they go into the database.

The key is TOKEN_ENCRYPTION_KEY, a Fernet key. Losing it means every company must reconnect Gmail.
"""

from cryptography.fernet import Fernet

from app.config import get_settings


class MissingKey(RuntimeError):
    pass


def _fernet() -> Fernet:
    key = get_settings().token_encryption_key
    if not key:
        raise MissingKey("TOKEN_ENCRYPTION_KEY is not set. See README, 'Set up a customer company'.")
    return Fernet(key.encode())


def encrypt(plain: str) -> str:
    return _fernet().encrypt(plain.encode()).decode()


def decrypt(token: str) -> str:
    return _fernet().decrypt(token.encode()).decode()
