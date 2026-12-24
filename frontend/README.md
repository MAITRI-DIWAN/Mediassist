# MediAssist frontend (Next.js, TypeScript, MUI, TanStack Query, axios)

```
npm install
npm run dev        # http://localhost:3000, proxies /api/* to the backend (BACKEND_URL, default http://localhost:8000)
npm run typecheck && npm run build
```

## Structure

```
app/                 Route files only. Compose components; no logic, no data fetching.
components/
  ui/                Reusable primitives (Button, Card, Badge, Avatar, Dialog, ConfirmDialog, StateMessage,
                     AsyncContent (renders a useQuery result), Section, PageHeader, Container, Pill, Tag). Typed props, no business logic.
                     Always import from "@/components/ui".
  layout/            Site chrome: Header, Footer, Logo, PatientSwitcher.
  features/<name>/   Feature components (home, specialities, doctors, booking, appointments, assistant).
                     Containers read data with TanStack Query hooks (hooks/queries) and own UI state; presentational pieces receive props.
hooks/               useAuth, useChat; hooks/queries/ = all TanStack Query hooks (useDoctors, useMyAppointments, useBookSlot, ...).
providers/           AppProviders (MUI + TanStack Query + auth), QueryProvider (QueryClient defaults, 401 handling, devtools), AuthProvider (who is signed in).
lib/api/             The only place that makes HTTP calls. client.ts (axios instance + ApiError), then one file per backend area.
lib/                 queryKeys (every cache key), safeRedirect (post-login redirects), cn, format, events (open-assistant), content (static demo content).
types/               Shared TypeScript types (API shapes, chat).
theme/               theme.ts: the single source of design truth (palette, typography, shape, component defaults).
```

## Styling (MUI)

- UI is built with **MUI (Material UI)**. There are **no hand-written CSS files** and no styling `className`s.
- Change colours, fonts, radii or component defaults **only in `theme/theme.ts`** (e.g. `palette.primary.main`).
  Components use theme keys (`color="primary"`, `sx={{ bgcolor: "background.paper" }}`), never raw hex values.
- One-off layout goes in the `sx` prop; anything used in 2+ places becomes a component in `components/ui/`.
- `providers/AppProviders.tsx` wires the MUI cache (App Router), `ThemeProvider` and `CssBaseline`.

## Conventions

- **Imports** use the `@/` alias. No `any`. `strict` TypeScript.
- **Server state = TanStack Query.** Components never call `fetch` and never hand-roll `useEffect` + `useState`.
  Read data with the hooks in `hooks/queries/` (`useSpecialties`, `useDoctors`, `useDoctor`, `useMyAppointments`) and render the
  result with `<AsyncContent state={query}>`. Identical queries share one cache entry, show cached data instantly, and refresh
  quietly in the background (30s default `staleTime`, set in `providers/QueryProvider.tsx`). 4xx errors are never retried;
  network/5xx errors are retried twice. Writes are never retried automatically (no double booking).
- **Cache keys live in one file**: `lib/queryKeys.ts`. Keys that depend on the signed-in patient include the patient id, so
  switching patient can never show another patient's data.
- **Writes = mutations** (`useBookSlot`, `useCancelAppointment`, `useRescheduleAppointment`). After any write (success or
  failure) they invalidate `bookingRelatedKeys`, so My Appointments, doctor pages and slot grids refresh by themselves.
  The AI assistant (`hooks/useChat.ts`) calls `invalidateBookingData` when it books/cancels, so site and assistant stay in sync
  without any custom event bus.
- **HTTP = axios.** All requests go through one axios instance in `lib/api/client.ts` (`baseURL: /api`, 30s timeout, no
  browser caching). A response interceptor converts every failure into `ApiError(status, message)`: server `detail` text for
  4xx (409 "slot no longer available", ...), a friendly "temporarily unavailable" for 502/503/504 (server internals are never
  shown), status 0 for network errors and timeouts. Aborted requests are left alone so TanStack Query can cancel them.
- **API functions**: add one under `lib/api/<area>.ts` (calls `request()`, takes `patientId` where needed and an optional
  `signal`), export it from `lib/api/index.ts`, then wrap it in a hook under `hooks/queries/` that passes TanStack Query's
  `signal` through. Identity is the HttpOnly session cookie (the browser sends it; JavaScript never sees it): API functions take no user id. Never call `fetch` or axios from a component.
- **Authentication**: `AuthProvider` asks `GET /auth/me` who is signed in (a 401 just means signed out). `useAuth()` returns
  `{ user, loading, error }`; `useLogin/useRegister/useLogout` (hooks/queries) change the session and clear the previous
  person's cached data. Wrap a page in `<RequireAuth roles={[...]}>` to show a sign-in prompt instead of private screens; the real
  access control is the gateway's. A 401 from any request signs the user out everywhere (QueryProvider). Post-login redirects go
  through `safeNext()` so a crafted `?next=` link cannot leave the site. Axios sends `X-Requested-By` (CSRF defence) automatically.
- **Devtools**: in development a TanStack Query button (bottom-left) shows every query, its state and its cache.

## Where to add things

| I want to add...        | Put it in                                                                              |
|-------------------------|----------------------------------------------------------------------------------------|
| A reusable primitive    | `components/ui/<Name>.tsx` (wrap an MUI component) + export in `components/ui/index.ts`        |
| A feature component     | `components/features/<feature>/<Name>.tsx` (MUI components + `sx`)                          |
| A page                  | `app/<route>/page.tsx` (thin: compose `PageHeader`, `Section`, feature components)       |
| A backend call          | `lib/api/<area>.ts` (+ type in `types/api.ts`) -> hook in `hooks/queries/` (+ key in `lib/queryKeys.ts`) |
| Shared client-only logic | `hooks/use<Name>.ts` (server data belongs in `hooks/queries/`)                          |
