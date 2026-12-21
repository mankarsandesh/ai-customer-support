"""Dashboard API. Every route is scoped to the signed-in user's company.

    uv run uvicorn app.main:app --reload --port 8000
"""

import re
from pathlib import Path
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from app import auth, db
from app.ai.context import CompanyContext
from app.ai.knowledge import DbKnowledgeBase
from app.ai.schemas import OTHER
from app.categories import suggestions
from app.config import get_settings
from app.domain import Company, User

Me = Annotated[User, Depends(auth.current_user)]
api = APIRouter(prefix="/api", dependencies=[Depends(auth.current_user)])

TOPIC_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{1,39}$")
MAX_TOPICS = 30


@api.get("/events")
def events(user: Me, limit: int = 100) -> list[dict]:
    return db.list_events(user.company_id, limit)


@api.get("/tickets")
def tickets(user: Me, limit: int = 100) -> list[dict]:
    return db.list_tickets(user.company_id, limit)


@api.get("/tickets/{ticket_id}/messages")
def ticket_messages(user: Me, ticket_id: int) -> list[dict]:
    return db.list_messages(user.company_id, ticket_id)


# ------------------------------------------------------------- settings


def inbox_state(company: Company) -> dict:
    """connected / waiting / needs_reconnect, from the stored connection or the .env inbox."""
    conn = db.get_gmail_connection(company.id)
    if conn is not None:
        status_ = "connected" if conn["status"] == "connected" else "needs_reconnect"
        return {"status": status_, "email": conn["email"]}
    s = get_settings()
    if company.slug == s.gmail_company_slug and s.google_refresh_token:
        return {"status": "connected", "email": None}
    return {"status": "waiting", "email": None}


def _settings_payload(company: Company) -> dict:
    return {**company.public(), "inbox": inbox_state(company)}


@api.get("/settings")
def settings(user: Me) -> dict:
    return _settings_payload(db.get_company(user.company_id))


class SettingsUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    business: str | None = Field(default=None, max_length=1000)
    tone: str | None = Field(default=None, max_length=2000)
    escalation_rules: str | None = Field(default=None, max_length=2000)
    sections: dict[str, str] | None = None

    @field_validator("sections")
    @classmethod
    def _topics(cls, value: dict[str, str] | None) -> dict[str, str] | None:
        if value is None:
            return None
        if len(value) > MAX_TOPICS:
            raise ValueError(f"At most {MAX_TOPICS} topics")
        for slug, about in value.items():
            if not TOPIC_SLUG.match(slug) or slug == OTHER:
                raise ValueError(
                    f"Topic name {slug!r}: use 2-40 lowercase letters, digits or dashes "
                    f"(and not {OTHER!r})"
                )
            if len(about) > 300:
                raise ValueError(f"Description of {slug!r} is longer than 300 characters")
        return {slug: about.strip() for slug, about in value.items()}


@api.put("/settings")
def update_settings(user: Me, body: SettingsUpdate) -> dict:
    fields = body.model_dump(exclude_none=True)
    if "sections" in fields:
        removed = set(db.get_company(user.company_id).sections) - set(fields["sections"])
        in_use = sorted(removed & set(db.list_sections(user.company_id)))
        if in_use:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"Delete the knowledge base entries in {', '.join(in_use)} before removing the topic",
            )
    company = db.update_company(user.company_id, **fields)
    return _settings_payload(company)


# ----------------------------------------------------------- onboarding


class OnboardingIn(SettingsUpdate):
    business: str = Field(max_length=1000)
    sections: dict[str, str]

    @field_validator("business")
    @classmethod
    def _business(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Describe what you sell and who your customers are")
        return value

    @field_validator("sections")
    @classmethod
    def _at_least_one_topic(cls, value: dict[str, str]) -> dict[str, str]:
        if not value:
            raise ValueError("Add at least one topic")
        return value


@api.get("/onboarding/suggestions")
def onboarding_suggestions(user: Me) -> dict:
    return suggestions(db.get_company(user.company_id).category)


@api.post("/onboarding/complete")
def complete_onboarding(user: Me, body: OnboardingIn) -> dict:
    db.update_company(user.company_id, **body.model_dump(exclude_none=True))
    return _settings_payload(db.mark_onboarded(user.company_id))


# ------------------------------------------------------- knowledge base


class KbEntryIn(BaseModel):
    section: str
    title: str = Field(min_length=1, max_length=120)
    content: str = Field(min_length=1, max_length=5000)


class KbUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    content: str = Field(min_length=1, max_length=5000)


@api.get("/knowledge-base")
def knowledge_base(user: Me) -> list[dict]:
    return db.list_kb_entries(user.company_id)


@api.post("/knowledge-base", status_code=201)
def create_knowledge_base_entry(user: Me, body: KbEntryIn) -> dict:
    if body.section not in db.get_company(user.company_id).sections:
        raise HTTPException(422, f"Unknown topic {body.section!r}. Add it in Settings first.")
    row = db.create_kb_entry(user.company_id, body.section, body.title.strip(), body.content.strip())
    if row is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This topic already has an entry with that title")
    return row


@api.put("/knowledge-base/{entry_id}")
def update_knowledge_base(user: Me, entry_id: int, body: KbUpdate) -> dict:
    try:
        row = db.update_kb_entry(user.company_id, entry_id, body.title.strip(), body.content.strip())
    except psycopg.errors.UniqueViolation:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This topic already has an entry with that title"
        ) from None
    if row is None:
        raise HTTPException(404, "Entry not found")
    return row


@api.delete("/knowledge-base/{entry_id}")
def delete_knowledge_base(user: Me, entry_id: int) -> dict:
    if not db.delete_kb_entry(user.company_id, entry_id):
        raise HTTPException(404, "Entry not found")
    return {"ok": True}


# ---------------------------------------------------------- try an email


class TryEmail(BaseModel):
    subject: str = Field(default="", max_length=200)
    body: str = Field(min_length=1, max_length=5000)


@api.post("/try")
def try_email(user: Me, body: TryEmail) -> dict:
    """Run the AI on a sample email. Nothing is sent or stored."""
    from app.ai.decide import decide

    company = db.get_company(user.company_id)
    email = f"--- Customer ---\nSubject: {body.subject}\n\n{body.body.strip()}"
    try:
        decision = decide(email, CompanyContext(company, DbKnowledgeBase(company.id)))
    except Exception as exc:  # model or network trouble: show it, don't crash
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"The AI could not answer: {exc}") from exc
    return decision.model_dump()


@api.post("/poll")
def poll_now(user: Me) -> dict[str, int]:
    from app.poller import inbox_for, poll_company

    company = db.get_company(user.company_id)
    make_gmail = inbox_for(company)
    if make_gmail is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No inbox is connected to this company")
    return {"handled": poll_company(company, make_gmail)}


app = FastAPI(title="AI customer support")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(auth.router)
app.include_router(api)

# Built React dashboard, mounted last so /api routes take precedence.
_static = Path(__file__).resolve().parent.parent / "dashboard" / "dist"
if _static.is_dir():
    app.mount("/", StaticFiles(directory=_static, html=True), name="dashboard")
