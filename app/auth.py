"""User logins, password changes and server-side sessions. Companies are created by the operator.

The session token lives only in an HttpOnly cookie; the database stores its SHA-256.
"""

from __future__ import annotations

import hashlib
import re
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field, field_validator

from app import db
from app.config import get_settings
from app.domain import User

COOKIE = "session"
MIN_PASSWORD = 10
_hasher = PasswordHasher()
# Compared against when the email is unknown, so both cases take the same time.
_DUMMY_HASH = _hasher.hash("not-a-real-password")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:30].strip("-")
    return slug if len(slug) >= 2 else "company"


def unique_slug(name: str) -> str:
    base = slugify(name)
    slug, n = base, 2
    while slug == "default" or db.slug_taken(slug):
        slug, n = f"{base}-{n}", n + 1
    return slug


def current_user(session: Annotated[str | None, Cookie(alias=COOKIE)] = None) -> User:
    user = db.get_session_user(token_hash(session)) if session else None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in")
    return user


def _start_session(response: Response, user: User) -> None:
    s = get_settings()
    token = secrets.token_urlsafe(32)
    expires = datetime.now(UTC) + timedelta(days=s.session_days)
    db.create_session(user.id, token_hash(token), expires)
    response.set_cookie(
        COOKIE, token, max_age=s.session_days * 86400, httponly=True,
        secure=s.session_cookie_secure, samesite="lax", path="/",
    )


class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        value = value.strip().lower()
        if not EMAIL.match(value):
            raise ValueError("Enter a valid email address")
        return value


class PasswordChange(BaseModel):
    new_password: str = Field(min_length=MIN_PASSWORD, max_length=200)
    # Not needed while the user still has the temporary password they just signed in with.
    current_password: str | None = Field(default=None, max_length=200)


def _me(user: User) -> dict:
    return {
        "email": user.email,
        "must_change_password": db.must_change_password(user.id),
        "company": db.get_company(user.company_id).public(),
    }


router = APIRouter(prefix="/api/auth")


@router.post("/login")
def login(body: Credentials, response: Response) -> dict:
    s = get_settings()
    row = db.get_user_by_email(body.email)
    password_ok = verify_password(row["password_hash"] if row else _DUMMY_HASH, body.password)
    if row is None or row["locked"] or not password_ok:
        if row is not None and not row["locked"]:
            db.record_login_failure(row["id"], s.max_login_failures, s.lockout_minutes)
        # Same answer for unknown email, wrong password and locked account.
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")
    db.reset_login_failures(row["id"])
    user = User(id=row["id"], company_id=row["company_id"], email=row["email"])
    _start_session(response, user)
    return _me(user)


@router.post("/logout")
def logout(response: Response, session: Annotated[str | None, Cookie(alias=COOKIE)] = None) -> dict:
    if session:
        db.delete_session(token_hash(session))
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(user: Annotated[User, Depends(current_user)]) -> dict:
    return _me(user)


@router.post("/password")
def change_password(
    body: PasswordChange,
    user: Annotated[User, Depends(current_user)],
    session: Annotated[str | None, Cookie(alias=COOKIE)] = None,
) -> dict:
    if not db.must_change_password(user.id):
        current = body.current_password or ""
        if not current or not verify_password(db.get_password_hash(user.id), current):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is wrong")
    db.set_password(user.id, hash_password(body.new_password), must_change_password=False)
    if session:
        db.delete_other_sessions(user.id, token_hash(session))
    return {"ok": True}
