# AI customer support agent

An AI agent that answers customer support emails for a small online store
(the fictional **Harbor & Pine**, selling inflatable paddle boards and flat-pack
shelving). It polls a Gmail inbox, drafts replies from a knowledge base, and
either answers or hands the email to a human. A small dashboard shows what it did.

Based on the [Datalumina customer support automation guide](https://learn.datalumina.com/docs/customer-support-automation).

**The model proposes, code decides.** Models classify the email and draft a reply.
Plain Python decides whether that reply goes out.

## How it works

```
Gmail inbox ──poll──▶ pipeline ──▶ guards ──▶ classifier (Haiku) ──▶ agent (Sonnet + KB tools)
                         │                                                  │
                         ▼                                                  ▼
                 Supabase (events, tickets,                      decide(): rules in Python
                 messages, knowledge_base)                       ├─ reply    → send / draft
                                                                 └─ escalate → acknowledgement
                                                                               + needs-human label
```

| Step | Where |
| --- | --- |
| Gmail client, reply threading, label handling | `app/gmail.py` |
| Poll loop (own process, never inside the API) | `app/poller.py` |
| One message end to end, idempotent with retries | `app/pipeline.py` |
| Database access | `app/db.py`, schema in `supabase/migrations/001_init.sql` |
| Knowledge base (Markdown → Supabase) | `knowledge_base/*.md`, `scripts/seed_knowledge_base.py` |
| Classifier, agent, replacement rules, decision | `app/ai/` |
| Admin API + dashboard | `app/main.py`, `dashboard/` |
| Golden evals | `evals/` |

### Guards (all in code)

Before any model call, a message is skipped if it was sent by the support address
itself, or is automated (bounces, `no-reply` senders, `Auto-Submitted`, bulk/list
mail). Threads labelled `needs-human` are left alone until a colleague removes the
label. Each message is claimed once in the `events` table, so restarts never
double-answer, and a failing message is retried at most `MAX_ATTEMPTS` times.

`decide()` then escalates, in this order, when: the email has attachments; the
classifier flags it (refund, anger, legal, safety, a specific order, prompt
injection, unknown topic); the agent escalates; the knowledge base doesn't answer;
the problem needs a team action (shipping a part, a new board, a replacement);
or the reply promises an action. Otherwise the reply is sent.

Escalations send the customer a short acknowledgement, label the thread
`needs-human` and store a **proposed action** for the team, e.g.
`Ship panels S-02, S-04 (order 305-7654321)`.

### Safe by default

`SEND_REPLIES=false` (the default) saves every reply as a **Gmail draft** in the
thread instead of sending it. Review the drafts, run the evals, then set
`SEND_REPLIES=true`.

## Setup

Needs Python 3.13, [uv](https://docs.astral.sh/uv/) and Node 22+.

```bash
uv sync
cp .env.example .env    # then fill it in, see below
```

1. **Anthropic:** set `ANTHROPIC_API_KEY`.
2. **Supabase:** create a project, run `supabase/migrations/001_init.sql` in the SQL
   editor, and set `DATABASE_URL` to the *Session pooler* connection string
   (port 5432, works over IPv4). Then load the knowledge base:
   `uv run python -m scripts.seed_knowledge_base`
3. **Gmail:** in Google Cloud, enable the Gmail API, configure the OAuth consent
   screen (add the support address as a test user), create an OAuth client of
   type *Desktop app* and save it as `credentials.json`. Then run
   `uv run python scripts/get_refresh_token.py` and copy the three values into `.env`.
4. **Dashboard:** set `DASHBOARD_PASSWORD`.

## Run locally

```bash
uv run python -m playground.try_pipeline "Which board for 95 kg?"   # one email, no Gmail
uv run watchfiles "python -m app.poller" app .env                   # poller
uv run uvicorn app.main:app --reload --port 8000                    # API
cd dashboard && npm install && npm run dev                           # dashboard on :5173
```

## Tests and evals

```bash
uv run pytest            # unit tests, no network or credentials needed
uv run python -m evals.run_evals          # 18 golden emails against the real models
uv run python -m evals.run_evals --db     # same, reading the KB from Supabase
AGENT_MODEL=anthropic:claude-haiku-5-5 uv run python -m evals.run_evals   # compare models
```

Aim for every golden case passing section and action before you turn on sending.
When a case fails, read its `reason`, change one thing (classifier instructions,
agent instructions or a KB entry) and rerun the whole set.

## Deploy (VPS with Docker Compose)

No domain, webhooks or open web port: the poller only makes outgoing calls and
the API listens on `127.0.0.1:8080`.

```bash
# on the server (firewall: allow only SSH from your IP)
git clone git@github.com:mankarsandesh/ai-customer-support.git && cd ai-customer-support
cp .env.example .env && chmod 600 .env   # fill in, POLL_INTERVAL_SECONDS=600
docker compose up -d --build
docker compose logs -f poller
curl http://127.0.0.1:8080/health

# on your laptop: open http://localhost:8080
ssh -L 8080:localhost:8080 user@your-server
```

Stop any local poller first, so two pollers don't answer the same inbox.
Update with `git pull && docker compose up -d --build`.
