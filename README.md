# MediAssist Hospitals

AI-assisted hospital website (fictional brand, synthetic data, **not medical advice**): a Next.js site backed by
three small services, with specialist AI agents that help patients triage symptoms and manage appointments.

## Architecture

```
Browser ──> Next.js (3000) ──/api/*──> Gateway (8000) ──┬──> Appointments service (8002)  owns doctors, slots, bookings
                                        public entry,   ├──> Records service (8003)       owns labs, medicines, allergies, visits
                                        auth, routing   ├──> Billing service (8004)       owns invoices, payments, insurance
                                                        └──> Agent service (8001)  orchestrator + triage + scheduling + records + billing
                                                                   │  (LLM: Ollama or Gemini)
                                                                   └── HTTP ──> Appointments, Records, Billing services
```

| Service | Owns | Notes |
|---|---|---|
| `services/gateway` | accounts, login sessions, roles, routing, request ids, error shaping | Only public entry. Allow-list of routes (with allowed roles) in `routes.py`. Identity comes only from the server-side session; client identity headers are dropped and the internal token added. |
| `services/agent` | agents, safety rules, LLM clients, chat sessions | Never reads appointment data directly: uses `clients/appointments.py` over HTTP. |
| `services/appointments` | doctors, specialities, slots, bookings (SQL database) | Rules in `domain.py`, SQL in `store.py`/`models.py`, HTTP in `routes.py`. Supports `?dry_run=true` previews for confirmation flows. |
| `services/records` | labs, medicines, allergies, past visits (SQL database) | Read-only for patients; every query filters on the patient id the gateway forwards. Demo data only in dev. |
| `services/billing` | invoices, payments, insurance cover (SQL database) | Money is whole cents. A payment is one conditional UPDATE and CHECK constraints: an invoice can never be overpaid. Staff and admins create invoices and record payments (a label such as cash/card, never card numbers). |
| `common/` | config, audit log, identity + internal-token helpers | Shared library, no business logic. |

Trust model: only the gateway authenticates users (see Accounts and security). Internal services accept a patient identity only together with the
`INTERNAL_TOKEN`, so browsers cannot reach or spoof them. Each service has `create_app(...)` for dependency injection.
Failure isolation: if one service is down the others keep working (e.g. with appointments down, emergency triage still
answers and the assistant reports that scheduling is unavailable).

## Database (appointments service)
SQLAlchemy 2.0; **PostgreSQL** in production, **SQLite** by default so the project runs with zero setup
(file: `.data/appointments.db`, created and seeded automatically; bookings survive restarts).
Booking is **atomic**: a conditional `UPDATE ... WHERE booked_by IS NULL` means two simultaneous requests can never both
win a slot, and a partial unique index stops a patient holding two appointments at the same time. Both are enforced by the
database, not just by application code.

Use PostgreSQL: create a database, then put the URL in `.env` (never commit it; URL-encode special characters in the password):
```
APPOINTMENTS_DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/mediassist
python scripts/db.py create-db     # creates the database if missing (needs CREATEDB rights)
python scripts/db.py status        # which database, row counts (password is never printed)
```
Other commands: `init` (create tables and seed an empty database), `reset --yes` (drop everything and reseed).
Run the store tests on PostgreSQL too by pointing `TEST_DATABASE_URL` at a SCRATCH database (its tables are dropped):
`$env:TEST_DATABASE_URL="postgresql+psycopg://USER:PASSWORD@localhost:5432/mediassist_test"; python -m pytest tests/appointments/test_store.py`.
Schema changes currently use `create_all`; adopt Alembic migrations before a production rollout.

## Accounts and security
- **Accounts and roles**: `patient`, `doctor`, `staff`, `admin`. Anyone can register, but only as a **patient**; an admin creates the other
  roles (`POST /admin/users`). Each route in `services/gateway/routes.py` lists the roles allowed to use it.
- **Passwords**: Argon2id hashes only; a password policy (10+ characters, a letter and a digit); constant-time login so response
  time does not reveal which e-mails exist; one identical error message for wrong e-mail, wrong password and inactive accounts.
- **Sessions**: a random token in an `HttpOnly`, `SameSite=Lax` cookie (add `COOKIE_SECURE=true` behind HTTPS). Only the token's
  SHA-256 is stored, so logging out or deactivating an account ends the session immediately, everywhere.
- **Abuse protection**: login attempts are rate-limited per account+IP and per IP (429 with `Retry-After`); sign-ups are limited too.
  State-changing requests must carry `X-Requested-By: mediassist` (CSRF defence); the frontend adds it automatically.
- **Demo accounts** (`services/gateway/demo_users.json`) exist for local development only: they are created only when
  `MEDIASSIST_ENV=dev`, and outside dev any that already exist are deactivated at startup. Create the first real admin with
  `python scripts/db.py create-admin --email you@example.org` (asks for the password).
- **Internal token**: outside dev `INTERNAL_TOKEN` has no default; a missing, short (<32) or well-known value stops the services.
- **Two-factor** (authenticator app) for admin, staff and doctor accounts, enforced outside dev. Set it up on the **My account** page.
- **Forgot password / e-mail verification**: needs a mail server (`SMTP_*`; without one, dev prints the mail to the console).
  With `EMAIL_VERIFICATION=true` (default outside dev) sign-up answers identically for new and existing addresses and
  people sign in only after confirming their e-mail.
- **Screens by role**: patients book and see their appointments; doctors see their own schedule (`/doctor/schedule`);
  staff and admins see all bookings (`/staff/appointments`); admins manage accounts (`/admin/users`).
- **Doctor tools** (`/doctor/schedule`): a doctor opens new slots, removes open ones, and takes time off (open slots in the period are
  removed; slots a patient already booked stay and are listed so the front desk can move them). From a booked row the doctor opens the
  patient's records (`/doctor/patients/<id>`) and can add a short visit note signed with their real name. Access to a patient's records
  exists only while that patient has booked with that doctor, and fails closed if the scheduling system cannot be reached.
- **Handoff queue** (`/staff/handoffs`, staff and admin): when the assistant passes a conversation to a person (an emergency, a technical
  problem, a request for a clinician) a case appears in the queue within seconds, emergencies first. Staff take a case, contact the
  patient, and close it with what happened. Repeat alerts from one patient fold into one case. A case stores who, a fixed reason
  label and the outcome, never what the patient typed. Set `HANDOFF_ALERT_EMAIL` to also get an e-mail (with no patient details) when a new
  emergency arrives.
- **Records and billing**: patients see their lab results, medicines, allergies and visits (`/records`) and their invoices and
  insurance (`/billing`); staff and admins create invoices and record payments (`/staff/billing`). The AI assistant answers the same
  questions from the same services. It shows what is recorded and never interprets results, advises on medicines or diagnoses.
- The gateway's accounts live in their own database (`GATEWAY_DATABASE_URL`; SQLite by default, PostgreSQL supported):
  `python scripts/db.py status --db gateway`.
- Also: `POST /auth/change-password|forgot-password|reset-password|verify-email|resend-verification`,
  `POST /auth/mfa/setup|enable|disable`, `POST /admin/users/{id}/reset-password|reset-mfa`.
- API: `POST /auth/register|login|logout`, `GET /auth/me`, `GET|POST /admin/users` (+ `/activate`, `/deactivate`); booking and
  chat endpoints are for patient accounts and act on the signed-in patient only.

## Setup
```
python -m pip install -r requirements.txt
copy .env.example .env          # then edit (never commit .env)
cd frontend && npm install
```
LLM: `MEDIASSIST_PROVIDER=ollama` (local and free; `ollama pull qwen2.5:3b`) or `gemini` (set `GEMINI_API_KEY`).
Gemini model: `GEMINI_MODEL` in `.env` (currently `gemini-3.8-flash`). Check your key's limits at aistudio.google.com/rate-limit:
the free tier of this model allows about 5 requests/minute and 20/day, and each chat turn uses 1-3 requests. For evals
(`python -m evals.run`, 70+ calls) use Ollama or a model with more quota, and add `--delay 13`.
`antigravity-*` models are agents that only work through Google's Interactions API, so they cannot be used here.

## Run
```
python scripts/dev.py           # gateway :8000, agent :8001, appointments :8002, records :8003, billing :8004  (--reload for auto-reload)
cd frontend && npm run dev      # website on http://localhost:3000
python scripts/chat.py          # optional terminal chat (standalone, no servers needed)
```
Single services: `python -m uvicorn services.<name>.main:app --port <port>`. Check everything with
`GET http://localhost:8000/health` (signed in as admin, `/health/services` also shows the internal services).

If you change the gateway port (`GATEWAY_PORT`), restart the frontend with `BACKEND_URL=http://localhost:<port>`
(`next dev` reads it at start; for `next build` + `next start` it is baked in at build time).

## Test
```
python -m pytest -q                         # 264 offline tests: domain, database store, each service's HTTP contract, full chain, triage logic
python -m evals.run                         # scored cases against the configured real LLM (40 cases)
python -m evals.run safety --delay 3        # one suite; delay helps free-tier rate limits
```
Tests build the real service apps in-process and connect them over HTTP exactly as production does, with a
deterministic fake LLM (`tests/fakes.py`).

## Layout
```
common/                     config, audit, http (identity + internal token)
services/
  gateway/                  main.py, routes.py (roles per route), routes_auth.py, auth.py, store.py, models.py, demo_users.json
  agent/                    main.py, bot.py, agents/ (orchestrator, triage, doctor_matching, scheduling, records, billing), clients/, core/ (llm, safety, state, session, ...)
  appointments/             main.py, routes.py, domain.py, store.py (SQL), models.py, db.py, seed.json
  records/ billing/         main.py, routes.py, store.py (SQL), models.py, seed.json
frontend/                   Next.js + TypeScript + MUI (theme/theme.ts is the single place for colours/typography; see frontend/README.md)
tests/                      appointments/, records/, billing/, agent/, gateway/, helpers.py, fakes.py
evals/                      *.jsonl cases + run.py
scripts/                    dev.py (run all services), db.py (database admin), chat.py, try_triage.py
```

## How triage works
1. Deterministic red-flag rules (chest pain, stroke signs, ...) answer instantly with an emergency message and a human handoff, no LLM.
2. Deterministic vitals check: impossible readings (e.g. "101 degrees Celsius") trigger a clarifying question instead of a guess.
3. Two-stage LLM assessment: targeted questions first (at most 2 rounds, enforced in code), then an assessment with the reason,
   a concrete next step, warning signs specific to the case, and general self-care.
4. For urgent/routine cases it offers the earliest real opening from the appointments service; a bare "yes" books it through the
   scheduling agent. Every sentence shown passes the output guard (no diagnosis, no medicines).

## Adding things
- **A new agent**: `services/agent/agents/<name>.py`, register it in `services/agent/bot.py`, add tests and eval cases.
- **A new service** (e.g. records, billing): its own folder under `services/` with `create_app()`, `routes.py`, `domain.py`,
  protected by `require_internal`; add an HTTP client in `services/agent/clients/`, a row in `gateway/routes.py`, and a port in
  `common/config.py` + `scripts/dev.py`.
- **A website endpoint**: add a row to `services/gateway/routes.py` and a function in `frontend/lib/api/`.

## Known limits (prototype)
No migrations tool yet (tables are created with `create_all`); chat sessions are still in memory;
Records, Billing, Doctor-matching and Staff-automation agents are not built yet (the orchestrator hands those to a human).

## Migrations and deployment
- Dev creates tables automatically (`AUTO_CREATE_TABLES`). Anywhere else the schema comes from Alembic:
  `alembic -n gateway upgrade head`, and the same with `appointments`, `records` and `billing`. After a model change:
  `alembic -n gateway revision --autogenerate -m "what changed"`, read the generated file, commit it.
  A database that was created by the dev auto-create and now needs migrating: `alembic -n gateway stamp head`.
- Production-style stack: copy `deploy.env.example` to `deploy.env`, fill it in, then
  `docker compose --env-file deploy.env up -d --build`. Only the web app (3000) is published; put a TLS proxy in front.
  First admin: `docker compose --env-file deploy.env run --rm migrate python scripts/db.py create-admin --email you@example.org`.
- CI (`.github/workflows/ci.yml`): tests (including migration checks), `pip-audit`, type check, `npm audit`, web build,
  image builds, compose validation. Dependabot keeps pip, npm, Docker and Actions up to date.
