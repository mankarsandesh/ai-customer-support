# Company setup by the operator, Gmail per company, first-login onboarding

## Intent

The owner sells the support desk to other companies and sets each one up personally. Public
sign-up goes away. For each customer company the operator runs setup commands that create the
company and its owner login and connect that company's own Gmail support inbox. The company owner
then signs in and fills in their business details in a short onboarding on first login.

Success: the operator can onboard a new paying company in a few minutes with two commands, the
company's emails are answered from its own inbox and knowledge base, and no company can see
another's data or mail.

## Goals

- No sign-up screen and no sign-up endpoint. Accounts exist only because the operator created them.
- `setup_company` command: creates a company with name, category and support email, plus the owner
  login, and prints a temporary password.
- `connect_gmail` command: connects the company's support inbox through Google, stores the access
  for that company, and checks it is the support email that was set up.
- The poller handles every connected company, each with its own Gmail access.
- First login: the owner replaces the temporary password with their own, then an onboarding screen collects business description, tone and sign-off, escalation
  rules and topics, prefilled from the category. The dashboard opens once it is done.
- The dashboard shows the inbox state: connected (with the address), waiting for connection, or
  needs reconnecting.
- README gets a "Set up a customer company" section with the exact steps.

## Non-goals

- No admin web page. Everything the operator does is a command (approach B is a later step).
- No public domain or HTTPS changes to the deployment.
- No mail providers other than Gmail.
- No billing, plans or usage limits.
- No more than one inbox per company.

## Anti-goals (failure even if it works)

- One company's mail, tickets or Gmail access readable by another company.
- Gmail access stored in plain text in the database.
- A broken or revoked connection for one company stopping the poller for the others.
- The existing inbox (company `default`, configured in `.env`) stops working after the upgrade.

## Constraints

- The server has no public address: the API listens on 127.0.0.1:8080 behind SSH. Google cannot
  redirect to it, so the Gmail approval cannot complete on the server by itself.
- The Google Cloud OAuth client is a "Desktop app" client (`credentials.json`, `GOOGLE_CLIENT_ID`,
  `GOOGLE_CLIENT_SECRET`). Desktop clients may redirect to `http://localhost`.
- The Docker image installs without dev dependencies, and `google-auth-oauthlib` is a dev
  dependency, so the connect command cannot rely on it.
- Gmail's `gmail.modify` permission is restricted. An app in "Testing" mode gets connections that
  expire after 7 days, and only listed test users can approve it. An app set to "In production"
  without Google's review keeps connections, shows an "unverified app" warning and is capped at
  100 accounts. Google Workspace admins can block unverified apps for their users.
- Every database function takes `company_id` first and filters on it (existing rule in `app/db.py`).
- Migrations are re-runnable SQL files applied in order by `scripts.migrate`.

## Approaches

- **A. Setup commands (chosen).** The operator runs `setup_company` and `connect_gmail` with
  `docker compose run`. The connect step prints a Google link; the inbox owner approves it and the
  operator pastes back the address their browser lands on. Works with the server as it is today and
  stores everything approach B would need later.
- **B. Admin page with a "send connect link".** Smoothest for clients, but Google must redirect to
  the server, so it needs a public domain with HTTPS. Deferred until there is one.
- **C. Clients forward mail to the desk's inbox.** No Google permission, but each client sets up
  forwarding by hand and replies come from the desk's address. Rejected.

The owner picked A, decided the company fills in its own details on first login, and asked for a
"choose your password" step before onboarding.

## Design

### Data (migration `003_company_setup.sql`)

- `companies` gains `category text not null default 'other'`, `support_email text`,
  `onboarded_at timestamptz` (null until onboarding is finished). Existing companies are marked
  onboarded by the migration, so current users don't see onboarding.
- `users` gains `must_change_password boolean not null default false`. `setup_company` and
  `create_user` (new login or reset) set it to true. Existing users keep false.
- New table `gmail_connections`: `company_id` (primary key, references companies, cascade delete),
  `email`, `refresh_token_encrypted`, `status` (`connected` or `needs_reconnect`), `last_error`,
  `connected_at`, `updated_at`. RLS on with no policies, like the other tables.
- Gmail ids become unique per company instead of globally: `events (company_id, gmail_message_id)`,
  `tickets (company_id, gmail_thread_id)`, `messages (company_id, gmail_message_id)`. Two mailboxes
  must never be able to collide on an id, and `start_event` must conflict on the per-company key.

### Encryption

Refresh tokens are encrypted with a key from a new `.env` setting, `TOKEN_ENCRYPTION_KEY`
(Fernet, from the `cryptography` package, added as a runtime dependency). Commands and the poller
refuse to run when a stored token exists and the key is missing. README explains how to generate the
key and that losing it means reconnecting every company.

### Categories

`online-store`, `software`, `services`, `hospitality`, `other`. Each has suggested topics (slug and
description) and a suggested tone. These live in one Python module and are used only to prefill
onboarding. The operator confirmed this list.

### `scripts.setup_company`

```
python -m scripts.setup_company --name "Kitecraft" --category online-store \
  --support-email support@kitecraft.co.uk --owner owner@kitecraft.co.uk
```

All four options are required. Validates the category, the email formats, and that the owner email
is not already a user. Creates the company (slug from the name, as today) and the owner login, and
prints the slug, the temporary password and the exact `connect_gmail` command to run next. It does
not touch Gmail.

`python -m scripts.setup_company --list` prints every company with its slug, support email, inbox
status and whether onboarding is finished, so the operator can see who still needs connecting.
*(Builder-check call: added so the operator has an overview without SQL.)*

Extra logins for a company and password resets keep using the existing `scripts.create_user`.

### `scripts.connect_gmail`

```
python -m scripts.connect_gmail --company kitecraft
```

1. Prints a Google consent URL for the company's support email (`login_hint`), with
   `access_type=offline`, `prompt=consent`, PKCE, and `redirect_uri=http://localhost`.
2. The inbox owner opens it, approves, and their browser lands on a `http://localhost/?code=...`
   page that does not load. They copy that address and send it to the operator (or the operator does
   it on a shared screen).
3. The operator pastes the address (or just the code). The command exchanges it for tokens at
   Google's token endpoint with a plain HTTP request (no `google-auth-oauthlib`).
4. It reads the Gmail profile and refuses if the address differs from the company's
   `support_email`, saying which account was approved.
5. It stores the encrypted refresh token with status `connected` and prints "Connected
   support@kitecraft.co.uk to Kitecraft".

Running it again replaces the connection (that is how reconnecting works). `--disconnect` removes it.

### Poller

Each cycle loads every company with a `connected` connection and builds a Gmail client from that
company's token. Companies are handled one after another; an error in one is logged and does not
stop the rest. If Google rejects the token (`invalid_grant`), the connection is set to
`needs_reconnect` with the error, and that company is skipped until reconnected.

The existing `.env` inbox keeps working: if the company named by `GMAIL_COMPANY_SLUG` has no stored
connection and `GOOGLE_REFRESH_TOKEN` is set, the poller uses the `.env` token for it, as today.

The dashboard's "Check inbox" (`POST /api/poll`) polls only the signed-in company, with the same
rules.

### API

- Remove `POST /api/auth/register`, the `Registration` model and the `ALLOW_SIGNUP` setting.
- `GET /api/auth/me` and `GET /api/settings` include `category`, `support_email`, `onboarded`, and
  `inbox`: `{ status: "connected" | "waiting" | "needs_reconnect", email }`. `inbox_connected` is
  replaced by this.
- `GET /api/auth/me` also includes `must_change_password`.
- `POST /api/auth/password` with `new_password` (at least 10 characters) and `current_password`.
  `current_password` is not required while `must_change_password` is true, since the user has just
  signed in with the temporary one. Success clears the flag and ends the user's other sessions.
- `GET /api/onboarding/suggestions` returns the category's suggested topics and tone.
- `POST /api/onboarding/complete` saves business, tone, escalation rules and topics (same validation
  as settings), requires a business description and at least one topic, and sets `onboarded_at`.

### Dashboard

- Login page: sign-in only. The "Create a company account" link and register form go; a line says
  "Accounts are set up by your provider."
- When `must_change_password` is true, the app first shows **Choose your password** (new password
  and confirm). This also appears on its own for a colleague or a reset login in a company that has
  finished onboarding.
- When `onboarded` is false, the app shows onboarding instead of the dashboard:
  1. **Your business**: what you sell and who your customers are (required), tone and sign-off
     (prefilled from the category).
  2. **Topics**: the category's suggested topics, editable, at least one; escalation rules.
  3. **Your inbox**: read-only. "Connected as support@…", or "Waiting for connection. We'll connect
     support@… with you." A "Finish setup" button completes onboarding.
- Settings gets a "Change password" card (current, new, confirm). *(Builder-check call: once
  owners choose their own password they need a way to change it again.)*
- Settings shows category and support email (read-only) and the inbox state, including "Needs
  reconnecting. Contact your provider." when the connection broke.
- All in the Harbor & Pine design system already in use.

### README

New section "Set up a customer company":

1. One-time Google Cloud: Gmail API on, Desktop OAuth client, consent screen. Either add each
   client's support address as a test user (connections expire every 7 days), or set the app to
   "In production" (unverified warning, 100-account cap, no expiry). Workspace clients may need
   their admin to allow the app.
2. One-time: set `TOKEN_ENCRYPTION_KEY` in `.env`, run the migration.
3. Per company: `setup_company`, send the owner their login, `connect_gmail` with the inbox owner,
   the owner signs in and finishes onboarding, then check with `docker compose logs -f poller`.

The sign-up mentions in README (`ALLOW_SIGNUP`, "Other companies create their own account") go.

## Testing

- Unit: category suggestions, consent URL contents, code-or-URL parsing, profile mismatch refusal,
  encryption round trip, `invalid_grant` marks `needs_reconnect`, one failing company doesn't stop
  the next.
- API: register is gone (404), `me` and settings include the new fields, onboarding validation and
  completion, isolation between two companies; password change with and without the temporary-password
  flag, wrong current password, other sessions ended.
- DB tests (throwaway Postgres): the migration runs twice cleanly; per-company uniqueness lets two
  companies store the same Gmail id.
- Existing tests that create companies through `/register` switch to a fixture that calls `db`
  directly.

## Left to the builder

File layout of the new modules, the exact wording of command output, how the consent URL is built,
and the onboarding screen's step layout within the design system.
