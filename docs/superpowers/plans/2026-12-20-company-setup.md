# Company Setup, Gmail per Company and First-Login Onboarding — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace public sign-up with operator setup commands, connect a Gmail inbox per company, poll every connected company, and walk new users through a password step and onboarding on first login.

**Architecture:** One migration adds company/user fields, a `gmail_connections` table and per-company Gmail-id uniqueness. A `provisioning` module (used by the setup command and tests) creates companies with an owner login. A `gmail_auth` module does the paste-back OAuth exchange with plain HTTP; tokens are Fernet-encrypted at rest. The poller builds one Gmail client per connected company. The React dashboard gains password and onboarding screens gated by `/auth/me`.

**Tech Stack:** FastAPI, psycopg 3, Postgres (Supabase), `cryptography` (Fernet), `httpx` (token exchange, promoted to a runtime dependency), React 19 + Tailwind v4.

**Spec:** `docs/superpowers/specs/2026-12-20-company-setup-design.md`

## Global Constraints

- Every `app/db.py` function touching company data takes `company_id` first and filters on it.
- Migrations are re-runnable (`if not exists`, `drop constraint if exists`), applied in file order.
- Categories, exactly: `online-store`, `software`, `services`, `hospitality`, `other`.
- Passwords: at least 10 characters (`auth.MIN_PASSWORD`).
- OAuth: scope `https://www.googleapis.com/auth/gmail.modify`, `access_type=offline`, `prompt=consent`, PKCE S256, `redirect_uri=http://localhost`, `login_hint=<support_email>`.
- Connection status values: `connected`, `needs_reconnect`. Inbox status values in the API: `connected`, `waiting`, `needs_reconnect`.
- `.env` setting `TOKEN_ENCRYPTION_KEY` (Fernet key). `ALLOW_SIGNUP` is removed.
- UI copy is sentence case and uses the Harbor & Pine components in `dashboard/src/components/ui.tsx`.
- Tests needing Postgres use the existing `pg` fixture (skipped without `TEST_DATABASE_URL`).

## Review Focus

1. Pasted redirect with extra whitespace, a full URL, or only the code: all must yield the code; a URL with `error=access_denied` must fail with "Access was not granted" (Task 5).
2. Approving with a different Google account than the support email: refuse and store nothing (Task 5).
3. One company's token revoked (`invalid_grant`): that company becomes `needs_reconnect`, the next company is still polled (Task 7).
4. A user whose password was reset in an already onboarded company: sees only the password screen, never onboarding (Tasks 3 and 8).
5. Running the migration on the live database twice: no error, existing companies stay onboarded (Task 1).

---

### Task 1: Migration and database functions

**Files:**
- Create: `supabase/migrations/003_company_setup.sql`
- Modify: `app/domain.py`, `app/db.py`
- Test: `tests/test_db_tenancy.py`

**Interfaces:**
- Produces:
  - `Company` gains `category: str = "other"`, `support_email: str | None = None`, `onboarded: bool = True`; `public()` includes all three.
  - `db.create_company(slug: str, name: str, category: str = "other", support_email: str | None = None, onboarded: bool = True) -> Company` (sets `onboarded_at = now()` when `onboarded`).
  - `db.COMPANY_FIELDS` unchanged; new `db.mark_onboarded(company_id: int) -> Company`.
  - `db.list_companies() -> list[Company]` ordered by name.
  - `db.create_user(company_id, email, password_hash, must_change_password: bool = False) -> User`.
  - `db.set_password(user_id: int, password_hash: str, must_change_password: bool = False) -> None`.
  - `db.must_change_password(user_id: int) -> bool`.
  - `db.delete_other_sessions(user_id: int, keep_token_hash: str) -> None`.
  - `db.get_password_hash(user_id: int) -> str`.
  - `db.save_gmail_connection(company_id: int, email: str, refresh_token_encrypted: str) -> None` (upsert, status `connected`, clears `last_error`).
  - `db.get_gmail_connection(company_id: int) -> dict | None` (keys: `email`, `refresh_token_encrypted`, `status`, `last_error`).
  - `db.list_connected_companies() -> list[tuple[Company, dict]]` (status `connected` only).
  - `db.mark_gmail_needs_reconnect(company_id: int, error: str) -> None`.
  - `db.delete_gmail_connection(company_id: int) -> bool`.

- [ ] **Step 1: Write failing tests** in `tests/test_db_tenancy.py`:
  - `test_migration_is_rerunnable_and_keeps_existing_companies_onboarded(pg)`: re-apply all migration files on `pg`; `db.get_company_by_slug("default").onboarded is True`.
  - `test_same_gmail_ids_in_two_companies(pg)`: `two_companies()`; `upsert_ticket` with `"thread-1"` for both returns two different ids; `add_message` `"m1"` for both, each `list_messages` has 1 row; `start_event(acme.id,"m1") == 1` and `start_event(bolt.id,"m1") == 1`; second `start_event(acme.id,"m1") is None`.
  - `test_gmail_connection_lifecycle(pg)`: save for acme → `get_gmail_connection(acme.id)["status"] == "connected"`, bolt `None`; `list_connected_companies()` names `["Acme"]`; `mark_gmail_needs_reconnect` → status `needs_reconnect`, `last_error` set, list empty; save again → `connected`, `last_error is None`; `delete_gmail_connection` → `True` then `False`.
  - `test_new_company_fields(pg)`: `create_company("kc","Kitecraft","online-store","support@kc.test",onboarded=False)` → fields round-trip via `get_company`; `mark_onboarded` → `onboarded is True`.
  - `test_must_change_password_flag(pg)`: `create_user(..., must_change_password=True)` → `must_change_password(id) is True`; `set_password(id, h)` → `False`.
- [ ] **Step 2: Run** `TEST_DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:55432/postgres uv run pytest tests/test_db_tenancy.py -v` — expect the new tests to FAIL.
- [ ] **Step 3: Write `003_company_setup.sql`:** add `category text not null default 'other'` (check in the five values), `support_email text`, `onboarded_at timestamptz` to `companies`; `update companies set onboarded_at = coalesce(onboarded_at, created_at)` only for rows that existed before the column (do it inside a `do $$` block that runs only when the column was just added, by checking `information_schema` first). Add `must_change_password boolean not null default false` to `users`. Create `gmail_connections` per the spec with RLS on. Drop `events_gmail_message_id_key`, `tickets_gmail_thread_id_key`, `messages_gmail_message_id_key`; add unique `(company_id, gmail_message_id)` / `(company_id, gmail_thread_id)` constraints named `<table>_company_gmail_key` (drop-if-exists first).
- [ ] **Step 4: Update `db.py`:** the three `on conflict` targets become `(company_id, gmail_message_id)` / `(company_id, gmail_thread_id)`; add the functions above; `Company.from_row` reads `category`, `support_email`, `onboarded = row["onboarded_at"] is not None`.
- [ ] **Step 5: Run** the Step 2 command and `uv run pytest -q` — all pass.
- [ ] **Step 6: Commit** `feat(db): company setup fields, gmail connections, per-company gmail ids`.

### Task 2: Token encryption and categories

**Files:**
- Create: `app/crypto.py`, `app/categories.py`
- Modify: `app/config.py`, `pyproject.toml` (add `cryptography`, move `httpx` to runtime dependencies), `uv.lock`
- Test: `tests/test_crypto.py`, `tests/test_categories.py`

**Interfaces:**
- Produces:
  - `config.Settings.token_encryption_key: str = ""`; `allow_signup` removed.
  - `crypto.encrypt(plain: str) -> str`, `crypto.decrypt(token: str) -> str`; both raise `crypto.MissingKey` (a `RuntimeError`) when the key is unset.
  - `categories.CATEGORIES: dict[str, Category]` where `Category` is a frozen dataclass `label: str, tone: str, topics: dict[str, str]`; `categories.suggestions(category: str) -> dict` returning `{"tone": ..., "topics": {...}}` (unknown → `other`).

- [ ] **Step 1: Failing tests:** `test_round_trip` (set env key from `Fernet.generate_key()`, `decrypt(encrypt("x")) == "x"` and ciphertext ≠ `"x"`); `test_missing_key_raises`; `test_categories_are_exactly_the_five` (`set(CATEGORIES) == {...}`); `test_every_category_has_valid_topic_slugs` (each slug matches `main.TOPIC_SLUG`, not `"other"`, 3–6 topics, descriptions ≤ 300 chars, non-empty tone); `test_unknown_category_falls_back_to_other`.
- [ ] **Step 2: Run** `uv run pytest tests/test_crypto.py tests/test_categories.py -v` — FAIL (modules missing).
- [ ] **Step 3: Implement.** `uv add cryptography httpx` then `uv remove --dev httpx` if it was dev-only. Suggested topics per category: online-store `shipping, returns, products, payments, orders`; software `billing, account, bugs, features, integrations`; services `bookings, pricing, availability, cancellations`; hospitality `reservations, amenities, location, cancellations`; other `general, billing, account`. Tones: one friendly sentence each, ending with a sign-off placeholder like `Sign off with "Best wishes, the team".`
- [ ] **Step 4: Run** Step 2 command — PASS.
- [ ] **Step 5: Commit** `feat: token encryption and company categories`.

### Task 3: Provisioning, no sign-up, password change, `/auth/me`

**Files:**
- Create: `app/provisioning.py`
- Modify: `app/auth.py`, `tests/conftest.py`, `tests/test_auth.py`, `tests/test_api.py`
- Test: `tests/test_auth.py`

**Interfaces:**
- Consumes: Task 1 db functions, Task 2 `CATEGORIES`.
- Produces:
  - `provisioning.create_company_with_owner(name: str, category: str, support_email: str, owner_email: str) -> tuple[Company, str]` returns the company (`onboarded=False`) and the temporary password (`secrets.token_urlsafe(12)`); owner created with `must_change_password=True`. Raises `ValueError` with a readable message for unknown category, bad email, or taken owner email.
  - `auth.unique_slug` / `auth.slugify` stay where they are.
  - `GET /api/auth/me` and login responses: `{"email", "must_change_password", "company": company.public()}`.
  - `POST /api/auth/password` body `{"new_password": str, "current_password": str | None}` → `{"ok": true}`.
  - Test helper in `tests/conftest.py`: `make_company(name: str, owner_email: str, password: str = "correct-horse-1", onboarded: bool = True) -> TestClient` that provisions, sets the given password with the flag cleared, marks onboarded if asked, and returns a signed-in client.

- [ ] **Step 1: Rewrite tests.** Replace every `/register` use in `test_auth.py` and `test_api.py` with `make_company`. Delete `test_register_*`, `test_same_company_name_gets_a_new_slug`, `test_company_named_default_*`, `test_signup_can_be_closed`; move the slug cases to `test_provisioning_slugs` (`"Acme Kites"` twice → `acme-kites`, `acme-kites-2`; `"Default"` → `default-2`). Add:
  - `test_register_is_gone`: `POST /api/auth/register` → 404 or 405.
  - `test_provisioned_owner_must_change_password`: provision, log in with the temp password → `me["must_change_password"] is True`; `POST /api/auth/password {"new_password": "a-new-password-1"}` → 200; `me` flag `False`; login with old password → 401, new → 200.
  - `test_password_change_requires_current_when_not_forced`: flag cleared; without `current_password` → 400; wrong current → 400; right current → 200.
  - `test_password_change_ends_other_sessions`: two clients signed in as the same user; change on one; the other gets 401 on `/api/auth/me`, the changer still 200.
  - `test_short_new_password_rejected` → 422.
- [ ] **Step 2: Run** `TEST_DATABASE_URL=... uv run pytest tests/test_auth.py tests/test_api.py -v` — new tests FAIL.
- [ ] **Step 3: Implement.** Delete `Registration` and `register`. Add `provisioning.py`. Add the password route: verify current password unless `db.must_change_password(user.id)`; `db.set_password(user.id, hash, must_change_password=False)`; `db.delete_other_sessions(user.id, token_hash(session_cookie))`. Wrong current → 400 `"Current password is wrong"`.
- [ ] **Step 4: Run** Step 2 command and `uv run pytest -q` — PASS.
- [ ] **Step 5: Commit** `feat(auth): operator provisioning, remove sign-up, password change`.

### Task 4: Settings inbox state and onboarding API

**Files:**
- Modify: `app/main.py`
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: Task 1, Task 2 `suggestions`.
- Produces:
  - `main.inbox_state(company: Company) -> dict` → `{"status": "connected"|"waiting"|"needs_reconnect", "email": str | None}`; `connected` also when the company is the `.env` inbox (`GMAIL_COMPANY_SLUG` and `GOOGLE_REFRESH_TOKEN` set) without a stored connection, `email` then `None`.
  - `GET /api/settings` / `PUT /api/settings`: `{**company.public(), "inbox": inbox_state(company)}` (`inbox_connected` removed).
  - `GET /api/onboarding/suggestions` → `categories.suggestions(company.category)`.
  - `POST /api/onboarding/complete` body = `SettingsUpdate` fields; 422 when `business` blank or `sections` empty; saves via `db.update_company`, then `db.mark_onboarded`; returns the settings payload.

- [ ] **Step 1: Failing tests:** update `test_settings_round_trip` to assert `s["inbox"] == {"status": "waiting", "email": None}`; `test_inbox_state_reflects_connection` (save a connection → `connected` with email; mark needs reconnect → `needs_reconnect`); `test_onboarding_suggestions_follow_category` (provisioned `online-store` → `"shipping" in topics`); `test_onboarding_complete_requires_business_and_a_topic` (missing each → 422) and marks `me["company"]["onboarded"] is True`; `test_poll_requires_a_connected_inbox` (waiting → 403).
- [ ] **Step 2: Run** `TEST_DATABASE_URL=... uv run pytest tests/test_api.py -v` — FAIL.
- [ ] **Step 3: Implement** in `main.py`; replace `_inbox_connected` everywhere.
- [ ] **Step 4: Run** — PASS.
- [ ] **Step 5: Commit** `feat(api): inbox state and onboarding endpoints`.

### Task 5: Gmail OAuth paste-back helpers and per-company Gmail client

**Files:**
- Create: `app/gmail_auth.py`
- Modify: `app/gmail.py` (`_build_service(refresh_token: str | None = None)`, `Gmail.__init__(service=None, refresh_token=None)`)
- Test: `tests/test_gmail_auth.py`

**Interfaces:**
- Produces:
  - `gmail_auth.new_pkce() -> tuple[str, str]` (verifier, S256 challenge).
  - `gmail_auth.consent_url(client_id: str, login_hint: str, challenge: str) -> str`.
  - `gmail_auth.extract_code(pasted: str) -> str` — accepts a full redirect URL or a bare code; raises `gmail_auth.ConnectError("Access was not granted")` when the URL has `error=`; `ConnectError("No code found ...")` when neither.
  - `gmail_auth.exchange_code(code: str, verifier: str, client_id: str, client_secret: str, http: httpx.Client | None = None) -> str` returns the refresh token; raises `ConnectError` with Google's `error_description` on non-200 or no refresh token.
  - `gmail_auth.connect(company: Company, pasted: str, verifier: str, profile_email: Callable[[str], str] = ..., http=None) -> str` — exchanges, reads the profile address with the new token, raises `ConnectError("Approved as x@y, but this company's support email is support@z. Sign in with support@z.")` on mismatch (case-insensitive), else encrypts and calls `db.save_gmail_connection`; returns the email.
  - `gmail_auth.is_revoked(exc: Exception) -> bool` — true for google-auth `RefreshError` whose text contains `invalid_grant`.

- [ ] **Step 1: Failing tests** (no network: `httpx.MockTransport`; `profile_email` injected; `db.save_gmail_connection` monkeypatched):
  - `test_consent_url_has_required_params` — parse query: `client_id`, `redirect_uri == "http://localhost"`, `response_type == "code"`, `scope` exact, `access_type == "offline"`, `prompt == "consent"`, `code_challenge_method == "S256"`, `login_hint`.
  - `test_pkce_challenge_matches_verifier` (base64url SHA-256, no padding).
  - `test_extract_code` parametrized: `"  http://localhost/?code=4/abc&scope=x  "` → `"4/abc"`; `"4/abc"` → `"4/abc"`; `"http://localhost/?error=access_denied"` raises "Access was not granted"; `"http://localhost/"` raises.
  - `test_exchange_returns_refresh_token` and `test_exchange_error_is_readable` (`{"error":"invalid_grant","error_description":"Bad Request"}` → message contains `Bad Request`).
  - `test_connect_refuses_other_account` — nothing saved; `test_connect_saves_encrypted_token` — saved value ≠ plain token and decrypts to it.
- [ ] **Step 2: Run** `uv run pytest tests/test_gmail_auth.py -v` — FAIL.
- [ ] **Step 3: Implement** with `httpx.post` to `https://oauth2.googleapis.com/token` (`grant_type=authorization_code`, `redirect_uri=http://localhost`, `code_verifier`). Profile lookup builds `Gmail(refresh_token=token).address`.
- [ ] **Step 4: Run** — PASS, plus `uv run pytest tests/test_gmail.py -q`.
- [ ] **Step 5: Commit** `feat(gmail): paste-back OAuth and per-company credentials`.

### Task 6: Setup commands

**Files:**
- Create: `scripts/setup_company.py`, `scripts/connect_gmail.py`
- Modify: `scripts/create_user.py` (new logins and resets set `must_change_password=True`; docstring no longer mentions sign-up)
- Test: `tests/test_scripts.py`

**Interfaces:**
- Consumes: `provisioning.create_company_with_owner`, `gmail_auth.*`, `db.list_companies`, `db.get_gmail_connection`, `db.delete_gmail_connection`.
- Produces: `setup_company.main(argv: list[str] | None = None) -> int`, `connect_gmail.main(argv: list[str] | None = None, input_fn=input) -> int`.

- [ ] **Step 1: Failing tests** (pg; capsys):
  - `test_setup_company_creates_and_prints_next_step` — args `--name Kitecraft --category online-store --support-email support@kc.test --owner owner@kc.test`; exit 0; output contains `Temporary password:` and `python -m scripts.connect_gmail --company kitecraft`.
  - `test_setup_company_rejects_bad_category` → exit code 2 (argparse `choices`).
  - `test_setup_company_list` — after one setup, `--list` prints a row with `kitecraft`, `support@kc.test`, `waiting`, `onboarding not finished`.
  - `test_connect_gmail_flow` — monkeypatch `gmail_auth.connect` to return the email; `input_fn` returns a URL; output contains `Connected support@kc.test to Kitecraft`; unknown `--company` exits 1 with `No company`.
  - `test_connect_gmail_disconnect` — saved connection then `--disconnect` removes it.
- [ ] **Step 2: Run** `TEST_DATABASE_URL=... uv run pytest tests/test_scripts.py -v` — FAIL.
- [ ] **Step 3: Implement.** `connect_gmail` prints numbered instructions: open the link signed in as the support email, click Allow, copy the address of the page that fails to load, paste it here. Requires `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `TOKEN_ENCRYPTION_KEY`; exits 1 naming whichever is missing. `ConnectError` → print message, exit 1.
- [ ] **Step 4: Run** — PASS.
- [ ] **Step 5: Commit** `feat(scripts): setup_company and connect_gmail`.

### Task 7: Poller for every connected company

**Files:**
- Modify: `app/poller.py`, `app/main.py` (`/api/poll`)
- Test: `tests/test_poller.py`

**Interfaces:**
- Consumes: `db.list_connected_companies`, `db.mark_gmail_needs_reconnect`, `crypto.decrypt`, `gmail_auth.is_revoked`, `Gmail(refresh_token=...)`.
- Produces:
  - `poller.inboxes() -> list[tuple[Company, Callable[[], Gmail]]]` — stored connections plus the `.env` inbox company when it has no stored connection and `GOOGLE_REFRESH_TOKEN` is set.
  - `poller.poll_company(company: Company, make_gmail: Callable[[], Gmail]) -> int` — marks `needs_reconnect` and returns 0 when `is_revoked`; other exceptions propagate.
  - `poller.poll_all() -> int` — loops `inboxes()`, logs and continues on any exception.
  - `poller.inbox_for(company: Company) -> Callable[[], Gmail] | None` used by `/api/poll`.

- [ ] **Step 1: Failing tests** (monkeypatched db/factories, no network): `test_poll_all_continues_after_one_company_fails`; `test_revoked_token_marks_needs_reconnect` (factory raises `RefreshError("invalid_grant: Token has been expired or revoked.")` → `mark_gmail_needs_reconnect` called with that company id, next company still polled); `test_env_inbox_used_only_without_stored_connection`.
- [ ] **Step 2: Run** `uv run pytest tests/test_poller.py -v` — FAIL.
- [ ] **Step 3: Implement**; `main()` calls `poll_all()`; `/api/poll` uses `inbox_for` (None → 403 `"No inbox is connected to this company"`).
- [ ] **Step 4: Run** `uv run pytest -q` — PASS.
- [ ] **Step 5: Commit** `feat(poller): poll every connected company`.

### Task 8: Dashboard: sign-in only, password screen, onboarding, settings

**Files:**
- Create: `dashboard/src/pages/ChoosePassword.tsx`, `dashboard/src/pages/Onboarding.tsx`
- Modify: `dashboard/src/lib/types.ts`, `dashboard/src/App.tsx`, `dashboard/src/pages/Login.tsx`, `dashboard/src/pages/Settings.tsx`

**Interfaces:**
- Consumes: Task 3 `/auth/me`, `/auth/password`; Task 4 settings `inbox`, `/onboarding/suggestions`, `/onboarding/complete`.
- Produces: types `Inbox = { status: "connected" | "waiting" | "needs_reconnect"; email: string | null }`; `Company` gains `category`, `support_email`, `onboarded`; `Me` gains `must_change_password`; `Settings = Company & { inbox: Inbox }`.

- [ ] **Step 1:** Types. Remove register mode from `Login.tsx`; add the line "Accounts are set up by your provider."
- [ ] **Step 2:** `App.tsx` gate: `must_change_password` → `ChoosePassword`; else `!company.onboarded` → `Onboarding`; else dashboard. Both screens are full-page cards with the company brand and a log-out link.
- [ ] **Step 3:** `ChoosePassword`: new + confirm (min 10, must match), posts `{new_password}`; on success refetch `/auth/me`.
- [ ] **Step 4:** `Onboarding`: three steps with a progress indicator (1 Your business, 2 Topics, 3 Your inbox); prefill tone and topics from suggestions; step 1 requires business; step 2 requires ≥1 topic (same slug rules as Settings, reuse `slugify`); step 3 shows inbox state copy from the spec; "Finish setup" posts `/onboarding/complete` and updates `me`.
- [ ] **Step 5:** `Settings`: inbox card with the three states and the spec copy; read-only category label and support email in the Company card; "Change password" card (current, new, confirm).
- [ ] **Step 6: Verify:** `cd dashboard && npm run build` passes; screenshots (mock API) of password, each onboarding step, and settings in light and dark at 1440px and 390px.
- [ ] **Step 7: Commit** `feat(dashboard): password step, onboarding, inbox state`.

### Task 9: README

**Files:** Modify `README.md`, `.env.example`

- [ ] **Step 1:** Replace sign-up text with the spec's "Set up a customer company" section (one-time Google Cloud with the Testing vs In-production trade-off and the Workspace note; one-time `TOKEN_ENCRYPTION_KEY` with the generate command `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` and the warning that losing it means reconnecting every company; per-company commands). Add `TOKEN_ENCRYPTION_KEY=` to `.env.example`, remove `ALLOW_SIGNUP`.
- [ ] **Step 2: Verify:** `grep -n "ALLOW_SIGNUP\|sign-up form\|register" README.md .env.example app dashboard/src` → no hits.
- [ ] **Step 3: Commit** `docs: operator setup guide`.
