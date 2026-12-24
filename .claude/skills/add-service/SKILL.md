---
name: add-service
description: Use when adding a new backend microservice to MediAssist (records, billing, notifications, ...). Gives the folder layout, security wiring, and checklist.
---

# Add a microservice

Layout under `services/<name>/`: `main.py` (`create_app(store=None)` + `app = create_app()`), `routes.py`, `domain.py`, `store.py` (SQLAlchemy repository), `models.py`, `db.py`, seed data, `__init__.py`. Copy the pattern in `services/appointments/`.

## Rules
- The service **owns its data** (its own database/URL setting, e.g. `<NAME>_DATABASE_URL`). Nothing else reads its tables.
- Writes that must not race (claiming a slot, spending a balance) are ONE conditional `UPDATE ... WHERE <still-free>` checked by `rowcount`, plus a DB constraint for invariants; never read-then-write in Python.
- Open the database at startup (lifespan), not at import.
- Router: `APIRouter(dependencies=[Depends(require_internal)])` from `common.http`. `/health` stays open. Patient-scoped endpoints take the identity from `Depends(require_patient)`.
- `create_app(store=None)` so tests can inject fresh data.
- Audit with `common.audit.audit(..., service="<name>")`: hashes, ids and labels only, never raw PHI.
- Config (port, URL, timeout) goes in `common/config.py`; add the service to `scripts/dev.py`.

## Wire-up checklist
1. Endpoints + `tests/<name>/test_domain.py`, `test_api.py` (token required, identity required, errors).
2. `services/agent/clients/<name>.py` if agents need it (timeouts, `ToolError` on failure).
3. Rows in `services/gateway/routes.py` for what the website needs (set `auth=True` and `roles=(...)` for anything private: who may call it is decided there, never in the browser), and a downstream client in `gateway/main.py`. Internal services read the user from the gateway's `X-Patient-Id` / `X-User-Id` / `X-User-Role` headers (only trusted together with the internal token).
4. Gateway test in `tests/gateway/` incl. "service down -> 503" behaviour.
5. Update README architecture table.
