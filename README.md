# AI customer support agent

An open-source AI agent that answers customer support emails in Gmail, using a
company's own knowledge base. Each email gets a reply, or is handed to a human with
a suggested next step.

- **Works in the Gmail you already use.** There's no helpdesk to move to. Replies
  land as drafts in the original thread (or are sent, once you turn sending on).
- **The model proposes, code decides.** Claude classifies each email and drafts a
  reply. Plain Python rules decide whether the reply goes out. Refunds, angry
  customers, legal or safety issues, attachments and anything the knowledge base
  doesn't cover go to a human.
- **Multi-company.** One installation serves many companies, each with its own
  inbox, settings, knowledge base and dashboard login.
- **Try before it touches a customer.** The dashboard's **Try an email** shows how
  the AI would answer any email you paste in.

Stack: Python 3.13 (FastAPI, Pydantic AI), Postgres, React + Vite dashboard,
Anthropic Claude models, Gmail API.

Based on the [Datalumina customer support automation guide](https://learn.datalumina.com/docs/customer-support-automation).

## Contents

- [Quick start (10 minutes, no Gmail)](#quick-start-10-minutes-no-gmail)
- [Full setup](#full-setup)
  - [1. Prerequisites](#1-prerequisites)
  - [2. Clone and install](#2-clone-and-install)
  - [3. Anthropic API key](#3-anthropic-api-key)
  - [4. Database](#4-database)
  - [5. Encryption key and login settings](#5-encryption-key-and-login-settings)
  - [6. Create tables and load the demo company](#6-create-tables-and-load-the-demo-company)
  - [7. Connect a Gmail inbox](#7-connect-a-gmail-inbox)
  - [8. Run it](#8-run-it)
  - [9. Turn on sending](#9-turn-on-sending)
- [Environment variables](#environment-variables)
- [Use your own knowledge base](#use-your-own-knowledge-base)
- [Set up a customer company](#set-up-a-customer-company)
- [How it works](#how-it-works)
- [Tests and evals](#tests-and-evals)
- [Deploy (VPS with Docker Compose)](#deploy-vps-with-docker-compose)
- [Troubleshooting](#troubleshooting)
- [Project structure](#project-structure)
- [Contributing](#contributing)
- [License](#license)

---

## Quick start (10 minutes, no Gmail)

See the AI answer emails on your machine before setting up Google. You need
[uv](https://docs.astral.sh/uv/getting-started/installation/), Node 22+,
Docker and an [Anthropic API key](https://console.anthropic.com/settings/keys).

```bash
# 1. Get the code and install dependencies (uv installs Python 3.13 if needed)
git clone https://github.com/mankarsandesh/ai-customer-support.git
cd ai-customer-support
uv sync

# 2. Start a local Postgres database
docker run -d --name support-db -e POSTGRES_PASSWORD=postgres -p 5432:5432 postgres:16

# 3. Create your settings file
cp .env.example .env
```

Open `.env` and set these four values (leave everything else as it is):

```bash
ANTHROPIC_API_KEY=sk-ant-...
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres
TOKEN_ENCRYPTION_KEY=        # paste the output of the command below
SESSION_COOKIE_SECURE=false  # local http only, never in production
```

```bash
# Generate TOKEN_ENCRYPTION_KEY
uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

# 4. Create the tables, load the demo company, create your login
uv run python -m scripts.migrate
uv run python -m scripts.seed_knowledge_base
uv run python -m scripts.create_user you@example.com   # prints a temporary password

# 5. Start the API (terminal 1) and the dashboard (terminal 2)
uv run uvicorn app.main:app --reload --port 8000
cd dashboard && npm install && npm run dev
```

Open http://localhost:5173 and sign in with your email and the temporary password.
You'll be asked to choose a new one. Then open **Try an email** and paste a
customer email, for example:

> Hi, one of the shelving panels arrived cracked. Can you send a new one? Thanks, Maria

The demo company is **Harbor & Pine**, a fictional shop selling paddle boards and
shelving. Its knowledge base is in [knowledge_base/](knowledge_base/).

To connect a real inbox, continue with [Full setup](#full-setup) from
[step 7](#7-connect-a-gmail-inbox).

---

## Full setup

### 1. Prerequisites

| Tool | Version | Used for |
| --- | --- | --- |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | latest | Python dependencies. It installs Python 3.13 for you. |
| [Node.js](https://nodejs.org/) | 22+ | Building and running the dashboard |
| Postgres | 15+ | Data. A [Supabase](https://supabase.com/) project or any Postgres works. |
| [Docker](https://docs.docker.com/get-docker/) | optional | Local Postgres and production deployment |
| Anthropic account | | [API key](https://console.anthropic.com/settings/keys) for the Claude models |
| Google account | | A Gmail or Google Workspace address used as the support inbox |

### 2. Clone and install

```bash
git clone https://github.com/mankarsandesh/ai-customer-support.git
cd ai-customer-support
uv sync                                  # Python dependencies, including dev tools
(cd dashboard && npm install)            # dashboard dependencies
cp .env.example .env                     # your settings; never commit this file
```

### 3. Anthropic API key

Create a key at [console.anthropic.com](https://console.anthropic.com/settings/keys)
and put it in `.env`:

```bash
ANTHROPIC_API_KEY=sk-ant-...
CLASSIFIER_MODEL=anthropic:claude-haiku-5-5   # cheap, fast: sorts each email
AGENT_MODEL=anthropic:claude-sonnet-5-5       # writes the reply
```

The defaults are fine to start. Every email costs one classifier call and, unless
it's skipped or escalated early, one agent call.

### 4. Database

Choose one option and set `DATABASE_URL` in `.env`.

**Option A: local Postgres with Docker** (easiest for trying it out)

```bash
docker run -d --name support-db -e POSTGRES_PASSWORD=postgres -p 5432:5432 \
  -v support-db:/var/lib/postgresql/data postgres:16
```
```bash
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres
```

**Option B: Supabase** (hosted, has a free tier)

1. Create a project at [supabase.com](https://supabase.com/).
2. Click **Connect** at the top of the project, choose **Session pooler**, and copy
   the connection string. Use the session pooler (port 5432), not the direct
   connection: it works on IPv4 networks.
3. Put it in `.env`, with your database password filled in:
   ```bash
   DATABASE_URL=postgresql://postgres.<project-ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres
   ```

**Option C: any other Postgres** (RDS, Neon, your own server). Use its normal
`postgresql://user:password@host:5432/dbname` connection string.

### 5. Encryption key and login settings

Each company's Gmail connection is stored encrypted in the database. Generate a key:

```bash
uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

```bash
TOKEN_ENCRYPTION_KEY=<the printed key>
SESSION_COOKIE_SECURE=false   # only while you use http://localhost; true in production
```

Keep the key with your other secrets. **If it's lost or changed, every company's
inbox has to be connected again.**

### 6. Create tables and load the demo company

```bash
uv run python -m scripts.migrate               # creates the tables; rerun after every update
uv run python -m scripts.seed_knowledge_base   # loads knowledge_base/ into the "default" company
uv run python -m scripts.create_user you@example.com
```

`migrate` creates a company with the slug `default`. That company is linked to the
Gmail inbox in `.env`. `create_user` prints a temporary password, which you change at
first sign-in.

### 7. Connect a Gmail inbox

The agent reads and replies to email through the Gmail API. You do this once in
Google Cloud.

1. **Create a project.** Open [console.cloud.google.com](https://console.cloud.google.com/)
   and create a new project (any name, for example "support-agent").
2. **Enable the Gmail API.** Go to **APIs & Services → Library**, search for
   **Gmail API** and click **Enable**.
3. **Set up the consent screen.** Go to **APIs & Services → OAuth consent screen**
   (called *Google Auth Platform* in newer consoles):
   - User type: **External** (or **Internal** if everything is in your Google Workspace).
   - Fill in the app name and your email.
   - Under **Data access** (or *Scopes*), add `https://www.googleapis.com/auth/gmail.modify`.
   - Under **Audience** (or *Test users*), add the support inbox address as a test user.
4. **Create the OAuth client.** Go to **APIs & Services → Credentials** (or
   **Clients**) → **Create credentials → OAuth client ID**. Application type:
   **Desktop app**. Download the JSON file and save it in the project root as
   `credentials.json`. It's in `.gitignore`, so never force-add it.
5. **Get a refresh token.** Run the script below. A browser opens; sign in **as the
   support inbox address** and click Allow.
   ```bash
   uv run python scripts/get_refresh_token.py
   ```
   It prints three lines. Copy them into `.env`:
   ```bash
   GOOGLE_CLIENT_ID=...
   GOOGLE_CLIENT_SECRET=...
   GOOGLE_REFRESH_TOKEN=...
   ```

**About the "Testing" status.** While the consent screen is in *Testing*, Google
expires the refresh token after **7 days**. Run `get_refresh_token.py` again when
that happens. To stop this, set the publishing status to **In production**. Without
Google's verification, people then see an "unverified app" warning when they click
Allow, and at most 100 accounts can connect. Reading and changing Gmail is a
*restricted scope*: going past 100 users needs Google's verification and a yearly
third-party security assessment.

### 8. Run it

Use three terminals:

```bash
# 1. Poller: checks the inbox every POLL_INTERVAL_SECONDS and handles new mail
uv run watchfiles "python -m app.poller" app .env

# 2. API, on port 8000
uv run uvicorn app.main:app --reload --port 8000

# 3. Dashboard, on http://localhost:5173 (it forwards /api to port 8000)
cd dashboard && npm run dev
```

Send a test email to the support inbox from another address. Within a minute, the
poller logs it and a reply shows up as a **draft** in that Gmail thread. The ticket
appears in the dashboard.

Only run **one** poller per inbox, or two pollers may answer the same email.

### 9. Turn on sending

`SEND_REPLIES=false` (the default) saves every reply as a Gmail draft instead of
sending it. Before you switch:

1. Read the drafts for a few days.
2. Run the evals (`uv run python -m evals.run_evals`, see [Tests and evals](#tests-and-evals))
   until every case passes.
3. Set `SEND_REPLIES=true` in `.env` and restart the poller.

---

## Environment variables

All settings are read from `.env` (see [.env.example](.env.example)) or the environment.

| Variable | Required | Default | What it does |
| --- | --- | --- | --- |
| `ANTHROPIC_API_KEY` | yes | | Anthropic key for the Claude models |
| `DATABASE_URL` | yes | | Postgres connection string |
| `TOKEN_ENCRYPTION_KEY` | yes | | Fernet key that encrypts each company's Gmail connection |
| `GOOGLE_CLIENT_ID` | for Gmail | | From your Desktop OAuth client |
| `GOOGLE_CLIENT_SECRET` | for Gmail | | From your Desktop OAuth client |
| `GOOGLE_REFRESH_TOKEN` | for Gmail | | From `scripts/get_refresh_token.py` |
| `GMAIL_COMPANY_SLUG` | no | `default` | The company whose tickets come from the inbox above |
| `CLASSIFIER_MODEL` | no | `anthropic:claude-haiku-5-5` | Model that sorts each email |
| `AGENT_MODEL` | no | `anthropic:claude-sonnet-5-5` | Model that writes replies |
| `POLL_INTERVAL_SECONDS` | no | `60` | How often the inbox is checked. Use `600` in production. |
| `MAX_ATTEMPTS` | no | `3` | Retries for a message that fails |
| `SEND_REPLIES` | no | `false` | `false`: save drafts. `true`: send replies. |
| `SESSION_COOKIE_SECURE` | no | `true` | Set `false` only for local http development |
| `SESSION_DAYS` | no | `14` | How long a dashboard login lasts |
| `MAX_LOGIN_FAILURES` | no | `10` | Failed logins before an account is locked |
| `LOCKOUT_MINUTES` | no | `15` | How long the lock lasts |

---

## Use your own knowledge base

The demo company lives in [knowledge_base/](knowledge_base/):

- [company.toml](knowledge_base/company.toml): name, what the business does, tone of
  voice, extra escalation rules, and the list of **topics** (`[sections]`).
- One Markdown file per topic, named after it (for example `shipping.md` for the
  topic `shipping`). Each `## Title` block in the file becomes one knowledge base entry.

```markdown
## How long does delivery take?
Orders ship within 1 working day. Delivery takes 2–4 working days in the UK.

## Do you ship abroad?
Not yet. We only ship within the UK.
```

Edit the files, then load them again (existing entries are updated, not duplicated):

```bash
uv run python -m scripts.seed_knowledge_base                     # the "default" company
uv run python -m scripts.seed_knowledge_base --company kitecraft # another company
```

Company owners can also edit their settings and entries in the dashboard, with no files
involved. Write entries as facts and policies, and say plainly when the team must act
(for example "we send a replacement part"). The AI escalates those instead of
promising them.

---

## Set up a customer company

There is no public sign-up: you create each company and connect its inbox yourself.
With Docker, put `docker compose run --rm api` in front of each command instead of
`uv run`.

### Once, before your first customer

1. **Google Cloud.** Use the same project and *Desktop app* OAuth client as your own
   inbox (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`). Make sure the consent screen has
   the `gmail.modify` scope, and decide its publishing status:
   - *Testing*: add each customer's support address as a test user. Connections
     **expire after 7 days** and must be redone with `connect_gmail`.
   - *In production* (without Google's verification): connections last until they
     are revoked, but customers see an "unverified app" warning when they click
     Allow, and at most 100 accounts can connect in total.

   If a customer uses Google Workspace, their admin may have to allow your app
   (Admin console → Security → API controls) before they can click Allow.
2. **Token key.** `TOKEN_ENCRYPTION_KEY` must be set (see [step 5](#5-encryption-key-and-login-settings)).
3. **Database.** `uv run python -m scripts.migrate` (again after every update).

### For each company

1. **Create the company and its owner's login:**
   ```bash
   uv run python -m scripts.setup_company --name "Kitecraft Ltd" --category online-store \
     --support-email support@kitecraft.co.uk --owner owner@kitecraft.co.uk
   ```
   Categories: `online-store`, `software`, `services`, `hospitality`, `other`. Each
   one suggests starting topics and a tone. The command prints the company's slug
   (here `kitecraft`) and a temporary password.
2. **Send the owner their login:** the dashboard address, their email and the
   temporary password. At first login they choose their own password, then fill in
   their business, tone, topics and escalation rules, then write their knowledge base.
3. **Connect their inbox** together with whoever can sign in to the support address
   (a call is easiest):
   ```bash
   uv run python -m scripts.connect_gmail --company kitecraft
   ```
   It prints a Google link. They open it, sign in **as the support address** and
   click Allow. The browser then lands on a `localhost` page that doesn't load. That's
   expected. They copy that page's address and send it to you, and you paste it into
   the command. It refuses an approval from any other Google account.
4. **Check that it works.** `docker compose logs -f poller` (or the poller's output)
   shows the company's inbox being checked. The owner's Settings page shows
   "Gmail connected".

### Later

| What | Command |
| --- | --- |
| See every company, its inbox status and onboarding | `uv run python -m scripts.setup_company --list` |
| Reconnect an inbox (expired or "Needs reconnecting") | `uv run python -m scripts.connect_gmail --company kitecraft` |
| Disconnect an inbox | `uv run python -m scripts.connect_gmail --company kitecraft --disconnect` |
| Add a colleague, or reset a forgotten password | `uv run python -m scripts.create_user person@kitecraft.co.uk --company kitecraft` |

Your own inbox in `.env` (`GOOGLE_REFRESH_TOKEN`, `GMAIL_COMPANY_SLUG`) keeps
working. To move it to the per-company setup, run
`uv run python -m scripts.connect_gmail --company default --support-email you@yourdomain.com`.

---

## How it works

```
Gmail inbox ──poll──▶ pipeline ──▶ guards ──▶ classifier (Haiku) ──▶ agent (Sonnet + KB tools)
                         │                                                  │
                         ▼                                                  ▼
                 Postgres (events, tickets,                      decide(): rules in Python
                 messages, knowledge_base)                       ├─ reply    → send / draft
                                                                 └─ escalate → acknowledgement
                                                                               + needs-human label
```

### Guards (all in code)

Before any model call, a message is skipped if it was sent by the support address
itself, or is automated (bounces, `no-reply` senders, `Auto-Submitted`, bulk/list
mail). Threads labelled `needs-human` are left alone until a colleague removes the
label. Each message is claimed once in the `events` table, so restarts never
double-answer, and a failing message is retried at most `MAX_ATTEMPTS` times.

`decide()` then escalates, in this order, when: the email has attachments; the
classifier flags it (refund, anger, legal, safety, a specific order, prompt
injection, unknown topic); the agent escalates; the knowledge base doesn't answer;
the knowledge base says the team must act (ship a part, replace an item);
or the reply promises an action. Otherwise the reply is sent (or saved as a draft).

Escalations send the customer a short acknowledgement, label the thread
`needs-human` and store a **proposed action** for the team, e.g.
`Ship panels S-02, S-04 (order 305-7654321)`.

---

## Tests and evals

```bash
uv run pytest            # no network or credentials needed
uv run ruff check .      # lint

# Database tests run against a throwaway Postgres (they WIPE it, never point at real data):
TEST_DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:5432/postgres uv run pytest

uv run python -m evals.run_evals          # 18 golden emails against the real models
uv run python -m evals.run_evals --db     # same, reading the inbox company from the database
AGENT_MODEL=anthropic:claude-haiku-5-5 uv run python -m evals.run_evals   # compare models

(cd dashboard && npm run build)           # type-check and build the dashboard
```

Get every golden case passing section and action before you turn on sending.
When a case fails, read its `reason`, change one thing (classifier instructions,
agent instructions or a KB entry) and rerun the whole set. The golden emails are in
[evals/golden_emails.py](evals/golden_emails.py). Add your own when you change the
knowledge base.

---

## Deploy (VPS with Docker Compose)

The [Dockerfile](Dockerfile) builds the dashboard and the API into one image.
[docker-compose.yml](docker-compose.yml) runs two services from it: `api` (dashboard and
API) and `poller`. No domain, webhooks or open web port are needed: the poller only
makes outgoing calls and the API listens on `127.0.0.1:8080`.

```bash
# On the server (firewall: allow only SSH from your IP)
git clone https://github.com/mankarsandesh/ai-customer-support.git && cd ai-customer-support
cp .env.example .env && chmod 600 .env   # fill in; POLL_INTERVAL_SECONDS=600, SESSION_COOKIE_SECURE=true
docker compose build
docker compose run --rm api python -m scripts.migrate               # create/upgrade tables
docker compose run --rm api python -m scripts.seed_knowledge_base   # load knowledge_base/
docker compose run --rm api python -m scripts.create_user you@example.com   # dashboard login
# Customer companies: see "Set up a customer company"
docker compose up -d
docker compose logs -f poller
curl http://127.0.0.1:8080/health

# On your laptop: forward the port over SSH, then open http://localhost:8080
ssh -L 8080:localhost:8080 user@your-server
```

The Gmail refresh token comes from a browser sign-in, so run
`scripts/get_refresh_token.py` on your laptop and copy the values into the server's
`.env`.

If you want customers to reach the dashboard on a domain, put a reverse proxy with
HTTPS in front of port 8080 (for example Caddy or nginx with Let's Encrypt), and keep
`SESSION_COOKIE_SECURE=true`.

Stop any local poller first, so two pollers don't answer the same inbox.

Update with:

```bash
git pull && docker compose build && docker compose run --rm api python -m scripts.migrate && docker compose up -d
```

The seed and create-user steps are only for the first setup.

---

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `TOKEN_ENCRYPTION_KEY is not set` | Generate one (see [step 5](#5-encryption-key-and-login-settings)) and put it in `.env`. |
| Sign-in seems to work but you land back on the login page | On plain `http://`, set `SESSION_COOKIE_SECURE=false` and restart the API. |
| Dashboard at :5173 shows errors or "failed to fetch" | The API must be running on port 8000; the dashboard forwards `/api` there. |
| Can't connect to Supabase | Use the **Session pooler** string (port 5432), not the direct connection, and check the password. |
| `No company with slug 'default'` | Run `uv run python -m scripts.migrate` first. |
| Gmail `invalid_grant` after about a week | The consent screen is in *Testing*, so the token expired. Run `get_refresh_token.py` (or `connect_gmail`) again, or move the app to *In production*. |
| "Access blocked" / "app has not completed verification" when signing in to Google | Add that address as a test user on the consent screen. |
| Workspace user can't click Allow | Their admin must allow your app: Admin console → Security → API controls. |
| Nothing happens when an email arrives | Check the poller is running and its logs. Automated mail, mail from the support address itself and threads labelled `needs-human` are skipped on purpose. |
| A reply was a draft, not sent | That's `SEND_REPLIES=false`, the safe default. |
| The same email answered twice | Two pollers are running against one inbox. Stop one. |

---

## Project structure

| Path | What's there |
| --- | --- |
| [app/gmail.py](app/gmail.py) | Gmail client, reply threading, labels |
| [app/poller.py](app/poller.py) | Poll loop (its own process, never inside the API) |
| [app/pipeline.py](app/pipeline.py) | One message end to end, idempotent with retries |
| [app/ai/](app/ai/) | Classifier, agent, `decide()` rules, per-company instructions |
| [app/db.py](app/db.py) | Database access; every query is scoped by company |
| [app/auth.py](app/auth.py) | Login, sessions, password change |
| [app/gmail_auth.py](app/gmail_auth.py), [app/crypto.py](app/crypto.py) | Connecting a company's Gmail; encrypting its token |
| [app/main.py](app/main.py) | Dashboard API; also serves the built dashboard |
| [dashboard/](dashboard/) | React + Vite + Tailwind dashboard |
| [scripts/](scripts/) | Migrate, seed, create users, set up companies, connect Gmail |
| [supabase/migrations/](supabase/migrations/) | SQL schema (plain Postgres, applied by `scripts.migrate`) |
| [knowledge_base/](knowledge_base/) | Demo company profile and knowledge base |
| [evals/](evals/) | Golden emails and the eval runner |
| [tests/](tests/) | Unit and database tests |

---

## Contributing

Issues and pull requests are welcome.

1. Fork the repo and create a branch.
2. Make your change with tests. Run `uv run ruff check .`, `uv run pytest` and
   `(cd dashboard && npm run build)`.
3. If you change the classifier, agent or decision rules, run the evals and say
   what changed in the pull request.

CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs the same checks on
every pull request.

**Security:** never commit `.env`, `credentials.json` or real customer emails. If you
find a security issue, please report it privately to the maintainer instead of
opening a public issue.

## License

[MIT](LICENSE)
