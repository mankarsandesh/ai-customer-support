"""Admin API and dashboard. Bind to localhost and reach it through an SSH tunnel.

    uv run uvicorn app.main:app --reload --port 8000
"""

import secrets
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import db
from app.config import get_settings

security = HTTPBasic()


def require_login(creds: Annotated[HTTPBasicCredentials, Depends(security)]) -> str:
    s = get_settings()
    ok_user = secrets.compare_digest(creds.username.encode(), s.dashboard_username.encode())
    ok_pass = secrets.compare_digest(creds.password.encode(), s.dashboard_password.encode())
    if not s.dashboard_password or not (ok_user and ok_pass):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Invalid credentials",
            headers={"WWW-Authenticate": "Basic"},
        )
    return creds.username


api = APIRouter(prefix="/api", dependencies=[Depends(require_login)])


@api.get("/login")
def login() -> dict[str, bool]:
    return {"ok": True}


@api.get("/events")
def events(limit: int = 100) -> list[dict]:
    return db.list_events(limit)


@api.get("/tickets")
def tickets(limit: int = 100) -> list[dict]:
    return db.list_tickets(limit)


@api.get("/tickets/{ticket_id}/messages")
def ticket_messages(ticket_id: int) -> list[dict]:
    return db.list_messages(ticket_id)


@api.get("/knowledge-base")
def knowledge_base() -> list[dict]:
    return db.list_kb_entries()


class KbUpdate(BaseModel):
    content: str


@api.put("/knowledge-base/{entry_id}")
def update_knowledge_base(entry_id: int, body: KbUpdate) -> dict:
    row = db.update_kb_entry(entry_id, body.content)
    if row is None:
        raise HTTPException(404, "Entry not found")
    return row


@api.post("/poll")
def poll_now() -> dict[str, int]:
    from app.poller import poll_once

    return {"handled": poll_once()}


app = FastAPI(title="AI customer support")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(api)

# Built React dashboard, mounted last so /api routes take precedence.
_static = Path(__file__).resolve().parent.parent / "dashboard" / "dist"
if _static.is_dir():
    app.mount("/", StaticFiles(directory=_static, html=True), name="dashboard")
