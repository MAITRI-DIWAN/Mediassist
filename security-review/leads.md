# Leads from scan_patterns.py

Repository: `D:\mediassist`  ·  platforms: common, web  ·  files scanned: 159

These are leads, not findings. Confirm each by reading the code; drop false positives and count them in the report.


## SHELL — Shell command execution  [common · security] — 33 hit(s)

Confirm: Is any argument built from input? Use argument lists, never shell strings.

- `frontend/next.config.mjs:10` — `return [{ source: "/api/:path*", destination: '${BACKEND}/:path*' }];`
- `frontend/app/locations/page.tsx:10` — `<PageHeader title="Our campuses" subtitle={'Emergency care is available 24x7. Call ${EMERGENCY_NUMBER} in an emergency.'} />`
- `frontend/components/features/appointments/AppointmentCard.tsx:27` — `<Button href={'/doctors/${a.doctor_id}'} variant="ghost" size="sm">`
- `frontend/components/features/assistant/AssistantWidget.tsx:57` — `background: (t) => 'linear-gradient(135deg, ${t.palette.primary.main}, ${t.palette.secondary.main})',`
- `frontend/components/features/assistant/AssistantWidget.tsx:95` — `background: (t) => 'linear-gradient(135deg, ${t.palette.primary.dark}, ${t.palette.primary.main})',`
- `frontend/components/features/assistant/AssistantWidget.tsx:101` — `{chat.userName ? 'Helping ${chat.userName}' : "Sign in to use the assistant"}`
- `frontend/components/features/assistant/ChatMessage.tsx:32` — `label={m.handoff ? '${m.agent} · human handoff' : m.agent}`
- `frontend/components/features/auth/RequireAuth.tsx:19` — `if (error) return <StateMessage variant="error">{'Cannot reach the server (${error}). Is the backend running?'}</StateMessage>;`
- `frontend/components/features/booking/BookingDialog.tsx:57` — `? 'You are signed in as ${user.role}. Booking is available to patient accounts.'`
- `frontend/components/features/booking/BookingDialog.tsx:58` — `: 'Create a free account or sign in to book ${slot.doctor} on ${formatWhen(slot.start)}.'}`
- `frontend/components/features/doctors/DoctorCard.tsx:26` — `<MuiLink component={Link} href={'/doctors/${d.id}'} underline="hover" color="text.primary">`
- `frontend/components/features/doctors/DoctorCard.tsx:46` — `<Button href={'/doctors/${d.id}'} size="sm">`
- `frontend/components/features/doctors/DoctorsList.tsx:28` — `router.replace('/doctors${str ? '?${str}' : ""}');`
- `frontend/components/features/doctors/DoctorsList.tsx:28` — `router.replace('/doctors${str ? '?${str}' : ""}');`
- `frontend/components/features/home/Hero.tsx:48` — `router.push('/doctors${q.trim() ? '?q=${encodeURIComponent(q.trim())}' : ""}');`
- `frontend/components/features/home/Hero.tsx:48` — `router.push('/doctors${q.trim() ? '?q=${encodeURIComponent(q.trim())}' : ""}');`
- `frontend/components/features/specialities/SpecialityCard.tsx:13` — `<CardActionArea component={Link} href={'/doctors?specialty=${s.key}'} sx={{ p: 2.5, height: "100%" }}>`
- `frontend/components/layout/Footer.tsx:61` — `<MuiLink href={'tel:${EMERGENCY_NUMBER}'} underline="none" sx={{ display: "block", color: "common.white", fontSize: 32, fontWeight: 800 }}>`
- `frontend/components/layout/Header.tsx:48` — `<MuiLink href={'tel:${EMERGENCY_NUMBER}'} underline="hover" sx={{ color: "common.white", fontWeight: 700 }}>`
- `frontend/components/layout/Logo.tsx:17` — `aria-label={'${BRAND} home'}`
- `frontend/components/ui/Avatar.tsx:26` — `background: (t) => 'linear-gradient(135deg, ${t.palette.primary.main}, ${t.palette.secondary.main})',`
- `frontend/hooks/useChat.ts:67` — `setMessages((m) => [...m, msg({ role: "bot", agent: "system", text: 'Error: ${(e as Error).message}' })]);`
- `frontend/lib/format.ts:25` — `return '${h12}:${String(mm).padStart(2, "0")} ${hh < 12 ? "AM" : "PM"}';`
- `frontend/lib/format.ts:29` — `return '${formatDay(start, true)} · ${formatTime(start)}';`
- `frontend/lib/safeRedirect.ts:8` — `export const loginHref = (next?: string) => (next && next !== "/" ? '/login?next=${encodeURIComponent(next)}' : "/login");`
- `frontend/lib/safeRedirect.ts:9` — `export const registerHref = (next?: string) => (next && next !== "/" ? '/register?next=${encodeURIComponent(next)}' : "/register");`
- `frontend/lib/api/appointments.ts:19` — `const res = await request<WriteEnvelope>('/appointments/${id(slotId)}', { method: "DELETE" });`
- `frontend/lib/api/appointments.ts:24` — `const res = await request<RescheduleEnvelope>('/appointments/${id(slotId)}/reschedule', {`
- `frontend/lib/api/catalog.ts:8` — `return s ? '?${s}' : "";`
- `frontend/lib/api/catalog.ts:14` — `request<Doctor[]>('/doctors${query(params)}', { signal });`
- `frontend/lib/api/catalog.ts:17` — `request<DoctorDetail>('/doctors/${encodeURIComponent(id)}', { signal });`
- `frontend/lib/api/catalog.ts:20` — `request<Slot[]>('/slots${query({ specialty: params.specialty, doctor_id: params.doctorId, date: params.date })}', {`
- `frontend/lib/api/client.ts:21` — `return 'Request failed (HTTP ${status})';`

## OUTBOUND-URL — Outbound request to a possibly untrusted URL (SSRF)  [common · security] — 3 hit(s)

Confirm: Where does the URL come from? Check allow-list, private-IP blocking after redirects, timeout and size cap.

- `services/agent/core/llm.py:43` — `with urllib.request.urlopen(req, timeout=self._timeout) as r:`
- `services/agent/core/llm.py:99` — `with urllib.request.urlopen(req, timeout=self._timeout) as r:`
- `tests/agent/test_gemini_client.py:46` — `def fake_urlopen(req, timeout=None):`

## OPEN-REDIRECT — Redirect to a request-controlled target  [common · security] — 3 hit(s)

Confirm: Is the target validated against an allow-list or a safe-URL helper? Is it rendered into href?

- `frontend/lib/safeRedirect.ts:1` — `/** Where to go after signing in. Only same-site paths are allowed, so a crafted '?next=https://evil.example' link`
- `frontend/lib/safeRedirect.ts:8` — `export const loginHref = (next?: string) => (next && next !== "/" ? '/login?next=${encodeURIComponent(next)}' : "/login");`
- `frontend/lib/safeRedirect.ts:9` — `export const registerHref = (next?: string) => (next && next !== "/" ? '/register?next=${encodeURIComponent(next)}' : "/register");`

## FAIL-OPEN — Check that may fail open  [common · security] — 1 hit(s)

Confirm: Is this around a signature, permission, consent or feature-flag check? On error it must deny.

- `services/appointments/store.py:187` — `except ValueError:`

## LOG-SENSITIVE — Possibly sensitive data in logs  [common · security] — 1 hit(s)

Confirm: Does the call log the value itself? Log events, not payloads; redact at the logger.

- `scripts/db.py:45` — `print(f"<redacted>")`

## ABUSE-CONTROLS — CAPTCHA or rate-limit configuration  [common · best-practice] — 40 hit(s) (capped)

Confirm: Is the CAPTCHA verified server-side? Do limits cover login, OTP, signup, payments and lookups? Fail-open backends?

- `services/agent/core/prompting.py:5` — `"""Stop user text from closing/opening our delimiter tags."""`
- `services/gateway/auth.py:62` — `class RateLimiter:`
- `services/gateway/auth.py:63` — `"""Sliding-window limiter (in memory: one process). 'allowed(key)' -> (ok, retry_after_seconds)."""`
- `services/gateway/main.py:21` — `from services.gateway.auth import RateLimiter`
- `services/gateway/main.py:23` — `from services.gateway.routes_auth import csrf_ok, current_user, make_limiters, router as auth_router`
- `services/gateway/main.py:38` — `limiters: dict[str, RateLimiter] | None = None,`
- `services/gateway/main.py:38` — `limiters: dict[str, RateLimiter] | None = None,`
- `services/gateway/main.py:66` — `app.state.limiters = limiters or make_limiters()`
- `services/gateway/main.py:66` — `app.state.limiters = limiters or make_limiters()`
- `services/gateway/main.py:66` — `app.state.limiters = limiters or make_limiters()`
- `services/gateway/routes_auth.py:26` — `def make_limiters() -> dict[str, auth.RateLimiter]:`
- `services/gateway/routes_auth.py:26` — `def make_limiters() -> dict[str, auth.RateLimiter]:`
- `services/gateway/routes_auth.py:28` — `"login_account": auth.RateLimiter(LOGIN_MAX_ATTEMPTS, LOGIN_WINDOW_SECONDS),   # per (ip, e-mail)`
- `services/gateway/routes_auth.py:29` — `"login_ip": auth.RateLimiter(LOGIN_MAX_ATTEMPTS * 4, LOGIN_WINDOW_SECONDS),    # per ip, across e-mails`
- `services/gateway/routes_auth.py:30` — `"register": auth.RateLimiter(10, 3600),`
- `services/gateway/routes_auth.py:99` — `limiter = request.app.state.limiters["register"]`
- `services/gateway/routes_auth.py:99` — `limiter = request.app.state.limiters["register"]`
- `services/gateway/routes_auth.py:100` — `ok, retry = limiter.allowed(_client_ip(request))`
- `services/gateway/routes_auth.py:103` — `limiter.record_failure(_client_ip(request))  # counts every attempt`
- `services/gateway/routes_auth.py:118` — `limiters = request.app.state.limiters`
- `services/gateway/routes_auth.py:118` — `limiters = request.app.state.limiters`
- `services/gateway/routes_auth.py:123` — `ok, retry = limiters[name].allowed(key)`
- `services/gateway/routes_auth.py:136` — `limiters["login_account"].record_failure(account_key)`
- `services/gateway/routes_auth.py:137` — `limiters["login_ip"].record_failure(ip)`
- `services/gateway/routes_auth.py:140` — `limiters["login_account"].reset(account_key)`
- `tests/helpers.py:49` — `def __init__(self, llm=None, store: Store | None = None, limiters=None):`
- `tests/helpers.py:61` — `limiters=limiters,`
- `tests/helpers.py:61` — `limiters=limiters,`
- `tests/helpers.py:73` — `def make_stack(llm=None, store: Store | None = None, limiters=None) -> Stack:`
- `tests/helpers.py:74` — `return Stack(llm, store, limiters)`
- `tests/agent/test_flows.py:113` — `def <redacted>():`
- `tests/gateway/test_auth.py:60` — `def <redacted>(stack):`
- `tests/gateway/test_auth.py:61` — `limiters = {"login_account": auth.RateLimiter(5, 300), "login_ip": auth.RateLimiter(20, 300),`
- `tests/gateway/test_auth.py:61` — `limiters = {"login_account": auth.RateLimiter(5, 300), "login_ip": auth.RateLimiter(20, 300),`
- `tests/gateway/test_auth.py:61` — `limiters = {"login_account": auth.RateLimiter(5, 300), "login_ip": auth.RateLimiter(20, 300),`
- `tests/gateway/test_auth.py:62` — `"register": auth.RateLimiter(3, 3600)}`
- `tests/gateway/test_auth.py:63` — `s = make_stack(limiters=limiters)`
- `tests/gateway/test_auth.py:63` — `s = make_stack(limiters=limiters)`
- `tests/gateway/test_auth.py:100` — `def <redacted>(stack):`
- `tests/gateway/test_auth.py:248` — `def <redacted>():`

## CORS — CORS configuration  [web · security] — 4 hit(s)

Confirm: Wildcard or regex origins with credentials, or localhost allowed in production?

- `.env:7` — `<redacted>://postgres:postgres@localhost:5432/mediassist`
- `common/config.py:41` — `# PostgreSQL (production):  postgresql+psycopg://USER:PASSWORD@localhost:5432/mediassist`
- `common/config.py:61` — `OLLAMA_HOST = os.getenv("OLLAMA_HOST_URL", "http://localhost:11434")`
- `frontend/next.config.mjs:1` — `const BACKEND = process.env.BACKEND_URL || "http://localhost:8000";`
