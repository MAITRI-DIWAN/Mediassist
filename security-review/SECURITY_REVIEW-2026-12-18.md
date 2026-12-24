# MediAssist security review (plain-language version)

Date: 2026-12-18 · Static read of the code only, nothing was run.
Full technical detail with file and line numbers: `SECURITY_REVIEW-2026-12-18-technical.md`

## The short version

The code itself is well written. Login, sessions, passwords, booking ownership checks and the chat confirmation step are all done properly.

The problems are mostly **unsafe defaults** and **missing operations features**. Two of them could expose patient data if the app is deployed as-is.

| Level | Count | Meaning |
|---|---:|---|
| Critical | 2 | Fix first. Patient data could be exposed. |
| High | 4 | Fix this week. |
| Medium | 6 | Fix this month. |
| Low | 3 | Tidy up later. |

## Fix status

| # | Status |
|---|---|
| 3 Login limits | Fixed in code: real client IP via `TRUSTED_PROXIES`, per-email limit, idle keys evicted. Counters are shared across workers through the gateway database outside dev (`RATE_LIMIT_BACKEND`). |
| 4 Secure cookie | Fixed: Secure by default; only `MEDIASSIST_ENV=dev` turns it off. |
| 5 Staff logins | Partly fixed: change-password and admin reset-password added (end all sessions), bigger common-password list. Two-factor (authenticator app) added: enrol, enable, disable, admin reset, enforced for admin/staff/doctor outside dev, replay-safe; web login shows a code box. No web screen yet for enrolling (API only). TOTP secrets are stored unencrypted in the database. |
| 6 Audit log | Fixed: audit logger now writes (stderr or `AUDIT_LOG_FILE`); logins, logouts, registrations, password changes and admin actions are logged. |
| Medium: chat limits | Fixed: 12 messages/min and 300/day per account (`CHAT_PER_MINUTE`, `CHAT_PER_DAY`), max 8 chats at once. |
| Medium: AI output in API | Fixed: triage `data` now holds structured fields only. |
| Medium: security headers | Fixed in `next.config.mjs` (CSP, frame blocking, nosniff, referrer, HSTS in production). CSP still allows inline scripts/styles. |
| Medium: body size | Fixed: oversized bodies rejected before being read. |
| Medium: dependencies | Fixed: pinned, `argon2-cffi` added, dev tools split out. `pip-audit` and `npm audit`: 0 known vulnerabilities. |
| Medium: Gemini | Partly fixed: identifiers redacted before sending; outside dev it refuses to start without `EXTERNAL_LLM_APPROVED=true`. **The data agreement itself is a decision for you or your privacy owner.** |
| Low: health endpoint | Fixed: `/health/services` is admin only; dev servers bind to 127.0.0.1. |
| Low: emergency phrases | Improved: more phrasings and typos, with tests. Non-English text is still not covered. |
| Low: sign-up reveals registered emails | Left as is (needs e-mail verification to fix). |
| Critical 1: internal token | Fixed: no default outside dev; missing, short or well-known token stops startup. Compose keeps internal services off the public network. |
| Critical 2: demo admin | Fixed: demo accounts never created outside dev; existing ones deactivated at startup; `create-admin` command for the first real admin. |
| Low: registration reveals emails | Fixed: with e-mail verification on, sign-up answers identically; forgot-password is identical for known and unknown addresses. |
| `.env` secrets (Low) | Not changed: rotate the Gemini key and database password yourself. |

## Fix first (Critical)

### 1. Internal services use a public password
- **Problem:** The booking and chat services are protected by one shared token. If nobody sets it, it becomes `dev-internal-token`, which is in the code.
- **Why it matters:** Anyone who can reach those services directly can pretend to be any patient and see, book or cancel their appointments.
- **Fix:** Refuse to start unless a strong token is set. Keep the internal ports closed to the internet.
- **Do now:** Block ports 8001 to 8004 from outside. Set a random token in every environment.
- **Where:** `common/config.py:34`, `common/http.py:33`

### 2. Demo accounts (including an admin) are created by default
- **Problem:** On first start the app creates six demo users, including an admin. Their passwords are written in the repo.
- **Why it matters:** Anyone who has seen the repo can log in as admin, list all users and create more accounts.
- **Fix:** Turn demo accounts off by default. Add a command to create the first real admin.
- **Do now:** In production set `SEED_DEMO_USERS=false` and deactivate the six demo users.
- **Where:** `common/config.py:55`, `services/gateway/demo_users.json`

Both are marked "provisional": they drop in severity if your live setup already avoids them. Checks are listed at the end.

## Fix this week (High)

| # | Problem | Why it matters | Fix |
|---|---|---|---|
| 3 | Login limits count by IP address, but all users appear to come from one IP (the web server). | 20 wrong passwords from anyone block **everyone** for 5 minutes. | Use the real client IP from the proxy. Limit per account. Store counters in Redis. |
| 4 | Session cookie is not marked `Secure` by default. | On plain HTTP the login cookie can be stolen on shared networks. | Default to Secure. Use HTTPS only. |
| 5 | Admin, staff and doctor logins use a password only. No MFA, no password change or reset. | One stolen password gives lasting access. It cannot be rotated. | Add MFA for staff roles. Add change and reset password. |
| 6 | The audit log is never set up, so events are probably not saved. Logins and admin actions are not logged at all. | After an incident you cannot tell who did what. | Configure the audit logger. Log logins, logouts and admin actions. |

## Fix this month (Medium)

- **No limit on AI chat use.** One user can run up the AI bill and slow everyone down. Add per-user limits.
- **AI output skips the safety filter in the API response.** The `data` field in the triage reply contains raw model text. The screen does not show it today, but the API returns it. Return only the filtered text.
- **No browser security headers** (CSP, frame blocking, HSTS). Add them in `next.config.mjs`.
- **Large request bodies are read before the size check.** Check size first.
- **`requirements.txt` is incomplete and unpinned.** `argon2-cffi` is missing and versions are not fixed. Pin versions and run `pip-audit` and `npm audit`.
- **Symptom text is sent to Google Gemini.** Confirm you have the right data agreement, or use the local model for real patients.

## Tidy up later (Low)

- `.env` holds a real-looking Gemini key and a weak database password (`postgres:postgres`). It is git-ignored, but this folder is not a git repo, so that could not be confirmed. Rotate the key if the folder was ever shared.
- `/health/services` is public and shows which internal services are up. The sign-up form reveals whether an email is already registered.
- Emergency detection uses keyword rules. They are good, but cannot catch every phrasing. Keep growing the test set in `evals/`.

## What is already good

- One place decides who the user is (the gateway). Clients cannot fake identity headers.
- Booking, cancelling and rescheduling all check that the appointment belongs to the patient.
- Passwords use argon2id. Session tokens are stored hashed. Logout really ends the session.
- Login errors and timing do not reveal which emails exist.
- CSRF is protected with a custom header plus SameSite cookies.
- Yes/no confirmation is done in code, not by the AI.
- The frontend shows AI text as plain text. No HTML injection spots were found.

## Checks to run on your real deployment

1. From outside, try to connect to ports 8001 to 8004. They should fail.
2. Confirm `INTERNAL_TOKEN` is set and not the default.
3. List users in each live database. No demo emails should exist.
4. Through the real front door, check that the gateway sees different client IPs.
5. Check the login response has a `Secure` cookie.
6. In staging, book a test appointment and look for the audit line in the logs.
7. Run `pip-audit` and `npm audit`.

## Not covered

Some agent files (base agent, conversation, vitals, doctor matching), most frontend pages, git history (not a repo), and the records and billing services (no code exists for them yet). This is not a penetration test or a legal compliance opinion. For a system with patient data, get an independent pen test at least yearly, and ask a HIPAA specialist to review if it applies to you.
