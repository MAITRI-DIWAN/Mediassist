# Security review: MediAssist

| | |
|---|---|
| Date | 2026-12-18 |
| Scope | Full folder `D:\mediassist` (not a git repository: no branch or commit; ~1,373 files incl. `node_modules`, ~159 source files scanned) |
| Commit | n/a (no git metadata, so history could not be scanned and `.gitignore` effect on `.env` cannot be confirmed) |
| Platforms detected | web (FastAPI gateway + services, Next.js 16 / React 19 frontend), GenAI (Gemini / Ollama agents) |
| Method | Static, read-only review; nothing executed. Scanner leads verified by reading code. |

> **Priority rule.** Critical = money can move wrongly or customer/patient data can be read or changed, confirmed in code, reachable by an outsider or any ordinary user (or the data already flows where it should not). Unconfirmed conditions count as true until a runtime check clears them (marked *provisional*). High = serious but needs a precondition, or a systemic weakness. Medium = defence-in-depth gap. Low = hygiene. Targets: Critical contain <=72 h then fix; High 7 days; Medium 30 days; Low 60-90 days.

## 1. Summary

| Priority | Findings | Count |
|---|---|---:|
| **Critical** | SR-01*, SR-02* | 2 |
| **High** | SR-03, SR-04, SR-05, SR-06 | 4 |
| **Medium** | SR-07, SR-08, SR-09, SR-10, SR-11, SR-12 | 6 |
| **Low** | SR-13, SR-14, SR-15 | 3 |

\* Provisional. 8 scanner groups were checked and dropped as false positives (see section 5).

Overall: the application code is well built. Identity is decided in one place (the gateway), downstream services check ownership server-side, confirmations are deterministic, passwords use argon2id, sessions are hashed server-side, CSRF uses a custom header plus SameSite, and the frontend renders model text as text. The serious issues are **insecure defaults that ship in the repo** and **missing operational controls**, not logic bugs.

Top three actions this week:
1. Make the service refuse to start in non-dev mode with the default `INTERNAL_TOKEN`, and confirm ports 8001/8002 are not reachable from outside.
2. Turn off demo-user seeding outside dev and remove the shared admin password from the repo; create the first admin by a one-off command.
3. Configure the audit logger so events are actually written somewhere durable.

## 2. Findings by priority

### Critical

#### SR-01 — Internal services trust one well-known shared token and a client-style identity header

**Priority:** CRITICAL (provisional: drops to Medium if a runtime check shows a strong `INTERNAL_TOKEN` is set in every environment and ports 8001/8002 are unreachable from outside the host/cluster) · **Category:** Security · **Platform:** Web

**Where in the code:**
- `common/config.py:34` (`INTERNAL_TOKEN`): defaults to a literal (`dev-internal-token`) when the variable is unset. `.env` (checked, value not shown) does not set `INTERNAL_TOKEN`; `.env.example` ships a placeholder.
- `common/http.py:33-43` (`require_internal`, `require_patient`): the only checks on the appointments and agent services are "token matches" and "`X-Patient-Id` is present". Whoever holds the token chooses which patient they are.
- `services/appointments/routes.py:11,72-94` and `services/agent/main.py:41-42`: all patient-scoped endpoints rely on those two headers.
- `scripts/dev.py:32`: services start with uvicorn's default bind and no host setting; the repo contains no Docker/compose/Kubernetes file, so production exposure is unknown.

**Evidence (trace):** request to `:8002/appointments` with `X-Internal-Token: <default>` and `X-Patient-Id: <any id>` → `require_internal` passes → `domain.my_appointments` / `cancel_appointment` / `book_slot` run as that patient. Patient ids are `patient-` + 10 hex chars (`services/gateway/store.py:61`) or demo ids such as `patient-001`, so they are guessable for demo data and enumerable only with effort for real data. The gateway's header stripping (`main.py:87-91`) protects only traffic that goes through the gateway.

**If not fixed:** Anyone who can reach an internal port, or any compromised internal component, can read, book and cancel any patient's appointments, and the default token is public knowledge.

**Fix:**
1. In `common/config.py`, read `INTERNAL_TOKEN` with no default when `ENV != "dev"` and raise at startup if it is missing or equals the dev value (length >= 32).
2. Bind internal services to loopback or a private network only (`--host 127.0.0.1` or cluster-internal service); never publish 8001/8002.
3. Long term: per-service credentials or mTLS, and sign the identity (short-lived signed JWT from the gateway carrying `patient_id`, audience = target service) instead of a bare header plus a shared secret.

```python
# common/config.py
INTERNAL_TOKEN = os.getenv("INTERNAL_TOKEN", "")
if os.getenv("MEDIASSIST_ENV", "dev") != "dev" and (len(INTERNAL_TOKEN) < 32 or INTERNAL_TOKEN == "dev-internal-token"):
    raise RuntimeError("INTERNAL_TOKEN must be set to a strong secret outside dev")
INTERNAL_TOKEN = INTERNAL_TOKEN or "dev-internal-token"
```

**Contain within 72 hours:** block 8001/8002 (and 8003/8004) at the firewall/security group; set a random `INTERNAL_TOKEN` in every environment and restart all services together. (Existing in-flight internal calls fail until all services share the new value.)

**Verification:** Confirmed in code (default and trust model) · Needs runtime check: from outside the deployment, try to connect to the internal ports; print whether `INTERNAL_TOKEN` equals the default in each environment (without logging it). · **Maps to:** OWASP Top 10 A01 broken access control / A05 misconfiguration; ASVS 1.9, 4.1; evidence relevant to HIPAA Security Rule access control (see section 3).

---

#### SR-02 — Demo accounts, including an admin, are created by default with passwords stored in the repo

**Priority:** CRITICAL (provisional: drops to High if a runtime check shows production has `SEED_DEMO_USERS=false` and none of the demo e-mails exist) · **Category:** Security · **Platform:** Web

**Where in the code:**
- `common/config.py:55` (`SEED_DEMO_USERS`): defaults to `true`.
- `services/gateway/main.py:53-54`: seeds on every startup against an empty database.
- `services/gateway/demo_users.json:2-7`: six accounts (admin, staff, doctor, patients) with literal passwords (length 14-16; values not reproduced here). The same strings appear in `tests/gateway/test_auth.py`.
- `services/gateway/routes_auth.py:159-175`: an admin can list every user (name, e-mail, role, ids) and create further staff/admin accounts.
- There is no other way to create the first admin, which makes it likely the seeded one is used in real deployments.

**Evidence (trace):** anonymous `POST /auth/login` with the demo admin e-mail and the password from the repo → `login` (`routes_auth.py:117`) → session cookie with role `admin` → `GET /admin/users` returns all accounts; `POST /admin/users` mints new privileged accounts. Rate limits (SR-03) slow but do not stop a targeted attempt with a known password.

**If not fixed:** Anyone who has seen the repository can sign in as admin and read or create accounts on any deployment that kept the defaults.

**Fix:**
1. Default `SEED_DEMO_USERS` to `false`; enable it only when `MEDIASSIST_ENV=dev`.
2. Remove passwords from `demo_users.json`: generate random ones at seed time and print them once, or load them from an env var.
3. Add a CLI (`python scripts/db.py create-admin`) that creates the first admin with an interactively supplied password; force a password change on first login.

**Contain within 72 hours:** in every non-dev environment set `SEED_DEMO_USERS=false`, deactivate or delete all six demo users (`/admin/users/{id}/deactivate`), and review `/admin/users` for unexpected accounts. Existing sessions of those users end immediately on deactivation.

**Verification:** Confirmed in code (default, committed credentials) · Needs runtime check: list users in each deployed database and compare with the demo e-mails. · **Maps to:** OWASP Top 10 A07 identification and authentication failures; ASVS 2.5.x default credentials.

---

### High

#### SR-03 — Login/registration throttling is per client IP and in memory, so it both fails to protect and can lock everyone out

**Priority:** HIGH · **Category:** Security / Best practice · **Platform:** Web

**Where in the code:**
- `services/gateway/routes_auth.py:67-68` (`_client_ip`): uses `request.client.host` only.
- `services/gateway/routes_auth.py:26-31,118-137`: limiters keyed on `ip|email` and on `ip` (20 failures per 5 minutes).
- `services/gateway/auth.py:62-85` (`RateLimiter`): process-local dict; keys never expire from the dict (only their timestamps do).
- `frontend/next.config.mjs:9-11`: the browser reaches the gateway through the Next.js rewrite, so the gateway sees the Next server's address for every user.

**Evidence (trace):** browser → Next rewrite → gateway; `_client_ip` is the same value for all patients. Twenty failed logins from anyone make `login_ip` return 429 for every user for five minutes, repeatable. With several uvicorn workers or replicas each process has its own counters, multiplying the allowed guesses. Behind a real reverse proxy the same collapse happens unless proxy headers are configured.

**If not fixed:** One person can keep all patients and staff from signing in, while a distributed guesser gets many more attempts than intended against a single account.

**Fix:**
1. Take the client address from a trusted proxy header only (uvicorn `--proxy-headers --forwarded-allow-ips=<proxy>` or a verified `X-Forwarded-For` from the Next server).
2. Keep the per-account counter (not tied to IP) as the main brake, plus exponential backoff or temporary lock with an alert.
3. Move counters to Redis (or the database) so they are shared across workers; evict idle keys.

**Verification:** Confirmed in code · Needs runtime check: from two different clients through the deployed front door, confirm the gateway logs different client addresses. · **Maps to:** OWASP Top 10 A07; ASVS 2.2.1.

---

#### SR-04 — Session cookie is not marked Secure by default

**Priority:** HIGH · **Category:** Security · **Platform:** Web

**Where in the code:**
- `common/config.py:54` (`COOKIE_SECURE`): defaults to `false`.
- `services/gateway/routes_auth.py:58-60` (`_set_cookie`): `secure=COOKIE_SECURE`. The cookie is otherwise good (HttpOnly, SameSite=Lax, 12 h).
- `.env.example:COOKIE_SECURE=false`; no HTTPS or HSTS configuration anywhere in the repo.

**Evidence (trace):** login/register → `_set_cookie` → cookie without `Secure`; any plain-HTTP request to the site sends it in clear text.

**If not fixed:** A person on the same network can capture the session cookie of a patient or admin and act as them, including viewing and cancelling appointments.

**Fix:** default to `true` unless `MEDIASSIST_ENV=dev`; serve only over HTTPS with HSTS (see SR-09); consider the `__Host-` cookie prefix.

**Verification:** Needs runtime check: inspect `Set-Cookie` on the deployed login response for `Secure`. · **Maps to:** ASVS 3.4.1; OWASP A02/A05.

---

#### SR-05 — Privileged accounts (admin, staff, doctor) have password-only sign-in, and there is no password change or reset

**Priority:** HIGH (confirmed systemic weakness) · **Category:** Security / Compliance · **Platform:** Web

**Where in the code:**
- `services/gateway/routes_auth.py:116-143` (`login`): single factor only for every role.
- `routes_auth.py` has no change-password, forgot-password, or "revoke all my sessions" endpoint; `services/gateway/store.py:90-96` only ends sessions on deactivation.
- Passwords: min 10 chars, one letter and one digit, six-entry blocklist (`auth.py:38-59`).

**Evidence (trace):** a guessed or phished admin password → `login` → full admin session; the user cannot rotate it and an admin can only deactivate the account.

**If not fixed:** One stolen staff password gives lasting access to account management and (as roles grow) patient data, with no way to rotate the credential.

**Fix:** add TOTP/WebAuthn at least for `admin`, `staff` and `doctor`; add change-password (re-authenticate, end other sessions) and an admin-initiated reset; check passwords against a breached-password list instead of the six-word blocklist.

**Verification:** Confirmed in code · **Maps to:** ASVS 2.1, 2.8; OWASP A07; evidence relevant to HIPAA person-or-entity authentication (caveat in section 3).

---

#### SR-06 — The audit trail is probably never written, and sign-in and admin actions are not audited

**Priority:** HIGH · **Category:** Compliance / Best practice · **Platform:** Web

**Where in the code:**
- `common/audit.py:7,20`: events go to `logging.getLogger("mediassist.audit").info(...)`.
- No `basicConfig`, `dictConfig` or handler exists anywhere under `services/` or `common/` (searched). Under uvicorn the root level is WARNING, so INFO records are dropped.
- `services/gateway/routes_auth.py:96-193`: no `audit(...)` call for login success/failure, logout, registration, user creation, activation or deactivation. Only booking and agent events call `audit`.

**Evidence (trace):** `domain.book_slot` → `audit("appointment.booked")` → logger with no handler and effective level WARNING → nothing stored. Admin creates a staff account → no record at all.

**If not fixed:** After an incident nobody can say who signed in, who changed which account, or whose appointments were touched.

**Fix:** configure the `mediassist.audit` logger (INFO, JSON, dedicated sink such as a file shipped to central storage with restricted access and retention); add audit calls (actor id, role, target id, outcome, request id, no free text or passwords) for login success/failure, logout, register, admin create/activate/deactivate, and any data-read endpoints; alert on bursts of failed logins.

**Verification:** Confirmed in code (no handler) · Needs runtime check: book a test appointment in a dev stack and look for the audit line. · **Maps to:** OWASP A09; ASVS 7.1; evidence relevant to HIPAA audit controls.

---

### Medium

#### SR-07 — No usage limits on the AI chat endpoint or on authenticated booking calls

**Priority:** MEDIUM · **Category:** Security / Best practice · **Platform:** Web / GenAI

**Where in the code:**
- `services/gateway/routes.py:29` and `main.py:69-104`: `/chat` has auth and a 64 KB body limit but no per-user rate or daily cap; `services/agent/main.py:41-61` runs each turn synchronously (up to the 90 s `AGENT_TIMEOUT`, `config.py:38`) and each turn makes at least one paid LLM call (`llm.py:86-121`, retries up to 4 times).
- Registration is open (10 per hour per IP, SR-03) so accounts are cheap.
- `services/agent/core/session.py:23-45`: 5,000 sessions held in memory, oldest evicted, which an attacker can use to push out real users' sessions.

**If not fixed:** A single user or script can run up the model bill and use all worker threads so legitimate patients, including those with an emergency question, get errors.

**Fix:** per-user and per-account limits on `/chat` (for example 20 per minute, 300 per day), a cap on concurrent in-flight chats, a spending alert on the Gemini key, and make sure the red-flag/emergency response path does not depend on the LLM being available.

**Verification:** Confirmed in code · **Maps to:** OWASP LLM Top 10 LLM10 (unbounded consumption).

---

#### SR-08 — Model output reaches the client unfiltered in `data`, bypassing the output guard

**Priority:** MEDIUM · **Category:** Security / Safety · **Platform:** GenAI

**Where in the code:**
- `services/agent/agents/triage.py:181` (`data=out.model_dump() | {...}`): returns `reasoning`, `recommended_next_step`, `self_care_tips`, `warning_signs` and `follow_up_questions` exactly as the model wrote them, even when `check_output` removed them from `reply` (`triage.py:144-156`).
- `services/agent/main.py:24,54-60`: `ChatOut.data` is passed through to the browser.
- The current UI only renders `reply` as text (`frontend/components/features/assistant/ChatMessage.tsx:45`), so today it is not shown, but any other client or future UI would display medication/diagnosis text that the guard blocked.

**If not fixed:** The medicine and diagnosis protections can be bypassed by anyone reading the API response (and by a future UI change).

**Fix:** build `data` from the already-filtered values (`parts`, `questions`, `warnings`, `tips`) and return only `urgency`, `status`, `suggested_slot`, `output_blocked`.

**Verification:** Confirmed in code · **Maps to:** OWASP LLM Top 10 LLM05 (improper output handling); MediAssist safety rules (no medication advice).

---

#### SR-09 — No browser security headers

**Priority:** MEDIUM · **Category:** Best practice · **Platform:** Web

**Where in the code:** `frontend/next.config.mjs:4-12` defines only `rewrites`; neither it nor the gateway (`services/gateway/main.py`) sets `Content-Security-Policy`, `X-Frame-Options`/`frame-ancestors`, `X-Content-Type-Options`, `Referrer-Policy` or `Strict-Transport-Security` (searched).

**If not fixed:** The booking and sign-in pages can be framed by another site (clickjacking) and have no second line of defence if an XSS bug is introduced later. No XSS sink was found today: no `dangerouslySetInnerHTML` or `innerHTML` in `frontend/`.

**Fix:** add an `async headers()` block in `next.config.mjs` with a strict CSP (self + required fonts/images), `frame-ancestors 'none'`, `nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, and HSTS in production.

**Verification:** Confirmed in code · **Maps to:** ASVS 14.4, 14.5; OWASP A05.

---

#### SR-10 — Gateway reads the whole request body before enforcing the size limit

**Priority:** MEDIUM · **Category:** Best practice · **Platform:** Web

**Where in the code:** `services/gateway/main.py:83-85` (`await request.body()` then `len(body) > MAX_BODY_BYTES`); `routes_auth.py` login/register use Pydantic bodies parsed by FastAPI with no size gate at all (the 64 KB limit only applies to forwarded routes).

**If not fixed:** An anonymous caller can send very large bodies to exhaust memory before the limit triggers.

**Fix:** reject on `Content-Length` before reading, stream with a running count, and cap at the reverse proxy; apply the same middleware to the auth router.

**Verification:** Confirmed in code.

---

#### SR-11 — Backend dependency manifest is incomplete and unpinned

**Priority:** MEDIUM · **Category:** Best practice · **Platform:** Web

**Where in the code:** `requirements.txt:1-7` has no `argon2-cffi` although `services/gateway/auth.py:6-7` imports `argon2`; `fastapi`, `uvicorn` and `httpx` are unpinned; `pytest` is mixed into runtime requirements; there is no lock file or hash pinning for Python (the frontend has `package-lock.json`).

**If not fixed:** A clean install can fail to start the gateway or pull an unreviewed newer version, and nothing proves which versions are running.

**Fix:** add `argon2-cffi`, pin exact versions (or use `pip-compile`/`uv lock` with hashes), split `requirements-dev.txt`, and run `pip-audit` / `npm audit` in CI. (No CI configuration exists in the repo.)

**Verification:** Confirmed in code · Needs runtime check: run `pip-audit` and `npm audit` in an isolated environment (not done here, since static review only).

---

#### SR-12 — Patient symptom text is sent to a third-party model provider by configuration

**Priority:** MEDIUM · **Category:** Compliance · **Platform:** GenAI

**Where in the code:** `.env:MEDIASSIST_PROVIDER=gemini` (value checked); `services/agent/core/llm.py:86-121` posts `system` and `user` text (symptoms, conversation history, appointment lists with doctor names and times) to `generativelanguage.googleapis.com`. The patient id is not sent, which is good, but free text can still identify a person and describe health.

**If not fixed:** Health information may be processed by a vendor without the contract, retention and region terms a healthcare provider normally needs.

**Fix:** confirm a data-processing agreement and zero-retention terms (or use the local Ollama provider for real patient data), tell patients in the UI, and add a redaction step for obvious identifiers (names, phone numbers, ids) before sending.

**Verification:** Needs a decision by the privacy owner / counsel; the code only shows the data flow. See section 3 for the regulatory caveat.

---

### Low

#### SR-13 — Local secrets in `.env`

**Priority:** LOW · **Category:** Best practice

`.env:2` holds a live-looking Gemini API key (53 characters) and `.env:7` a database URL with the weak default `postgres:postgres` credential. `.gitignore` excludes `.env`, but the folder is not a git repository, so ignoring and history could not be verified. **Fix:** rotate the Gemini key if this folder was ever zipped, shared or committed elsewhere; use a unique database password and a least-privilege database role (no superuser). Values are intentionally not reproduced here.

#### SR-14 — Unauthenticated health endpoint reveals internal topology; sign-up reveals registered e-mails

**Priority:** LOW · **Category:** Best practice

`services/gateway/main.py:118-127` (`/health/services`) is public and reports which internal services are up or down. `routes_auth.py:110-111` answers 409 "An account with this e-mail already exists", which lets anyone test whether an e-mail has an account (login itself is carefully uniform and timing-equalised). **Fix:** restrict `/health/services` to the internal network or admin role; make registration respond identically and send an e-mail instead (or accept the trade-off for usability knowingly).

#### SR-15 — Emergency detection is keyword rules, and coverage cannot be proven statically

**Priority:** LOW (safety note, not a vulnerability) · **Category:** Best practice

`services/agent/core/safety.py:27-59` is a deliberate, well-structured rule set that runs before the LLM (`triage.py:103-112`), with the model as a second chance (`triage.py:141-142`). Phrasing that no rule matches (for example "my arm has gone numb and heavy", other languages, misspellings) relies on the model. **Fix:** keep the evaluation set (`evals/`) growing with real phrasings and misspellings and add a regression gate in CI; the agent-eval skill in this repo covers this.

---

## 3. Compliance evidence

| Requirement | Evidence found | Status (priority) | Driven by | Caveat |
|---|---|---|---|---|
| HIPAA Security Rule: access control, unique user identification, authentication | Per-user accounts, argon2id, server-side sessions (positive); default internal token, demo admin, no MFA | **Critical** | SR-01, SR-02, SR-05 | Applies only if the operator is a covered entity or business associate; counsel decides. A dedicated HIPAA review is recommended. |
| HIPAA Security Rule: audit controls | Audit helper exists but is not configured to persist; sign-in and admin actions not recorded | **High** | SR-06 | Same as above |
| HIPAA / privacy: disclosure to a vendor | Symptom text sent to Gemini | **Medium** | SR-12 | Business-associate and data-protection terms are a legal question |
| OWASP Top 10 A01, A05, A07, A09 | See findings | up to **Critical** | SR-01 to SR-06 | Evidence mapping, not a compliance opinion |
| OWASP LLM Top 10 LLM05, LLM10 | `triage.py:181`; no `/chat` limits | **Medium** | SR-07, SR-08 | n/a |

The status is the highest priority among the findings behind the requirement. This is evidence mapping, not a compliance opinion.

## 4. Runtime checks needed

| # | Check (safe, for an authorised person in an isolated environment, synthetic data only) | Settles |
|---|---|---|
| 1 | From outside the deployment network, test whether ports 8001/8002 (and 8003/8004) accept connections | SR-01 |
| 2 | In each environment, confirm `INTERNAL_TOKEN` is set and differs from the dev default (compare hashes; do not print) | SR-01 |
| 3 | List users in each deployed gateway database and compare e-mails with `demo_users.json`; confirm `SEED_DEMO_USERS=false` | SR-02 |
| 4 | Through the real front door, check that failed-login counters differ per client address | SR-03 |
| 5 | Inspect the `Set-Cookie` header on login for `Secure`, `HttpOnly`, `SameSite` | SR-04 |
| 6 | Book a test appointment in a staging stack and look for the audit line in the log sink | SR-06 |
| 7 | Run `pip-audit` and `npm audit`; add `argon2-cffi` and reinstall into a clean venv | SR-11 |

## 5. Scope and limits

- **Reviewed (read in full):** `common/` (config, http, audit, db); gateway (`main`, `routes`, `routes_auth`, `auth`, `store`, `demo_users.json` structure); appointments (`main`, `routes`, `domain`, relevant parts of `store`); agent (`main`, `session`, `llm`, `tools`, `prompting`, `confirm`, `safety`, `clients/base`, `agents/scheduling`, `agents/triage`, part of `orchestrator`); frontend `lib/api/client.ts`, `lib/safeRedirect.ts`, `ChatMessage.tsx`, `next.config.mjs`; `scripts/dev.py`; `.env` / `.env.example` (masked); `requirements.txt`; scanner outputs.
- **Not reached:** `services/agent/core/base_agent.py`, `conversation.py`, `state.py`, `vitals.py`, `doctor_matching.py`, `bot.py` and the rest of `orchestrator.py`; most frontend pages and components (grep found no HTML-injection sinks or browser storage use); `services/appointments/store.py` seed/swap internals beyond the queries; `tests/` and `evals/` content; installed `node_modules`; git history (not a repository). Records and billing services are configured (`config.py:25-26,29-30,47-48`) but no code for them exists in the folder.
- **False positives dropped (8 groups):** SHELL x33 (JavaScript template literals, no shell calls); OUTBOUND-URL x3 (`llm.py` hosts come from config, not user input); OPEN-REDIRECT x3 (`safeNext` allows same-site paths only); FAIL-OPEN x1 (`store.py:187` returns `None` and the caller returns no slots, so it fails closed); LOG-SENSITIVE x1 (`scripts/db.py:45` hides the password); CORS x4 (no CORS middleware exists, matches are localhost defaults); ABUSE-CONTROLS x40 (informational, informed SR-03/SR-07); secrets in `tests/` (test fixtures); `.env` "tracked in repo" (not a git repo; see SR-13).
- Static review: business-logic flaws can be missed; this is not a penetration test or a compliance opinion. An independent penetration test at least yearly is recommended for a system handling patient data.
- Secrets are reported by location and type only; rotate anything listed as committed or shared.
