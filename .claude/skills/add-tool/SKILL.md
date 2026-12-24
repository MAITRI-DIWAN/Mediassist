---
name: add-tool
description: Use when giving an agent a new capability that reads or changes hospital data (list slots, get invoice, search records). Covers the service endpoint, the agent-side client method, auth scoping, and tests.
---

# Add an agent capability (microservice pattern)

Agents never touch data directly. A capability = an endpoint on the owning service + a method on a client in the agent service.

1. **Owning service** (`services/<service>/`):
   - Business rule in `domain.py` as a plain function (no HTTP). Take `patient_id` as an argument; raise `DomainError(message, status)` for rule violations with a patient-safe message.
   - Endpoint in `routes.py`. The router uses `Depends(require_internal)`; patient data endpoints also use `Depends(require_patient)` (identity comes from the gateway header, never from body/query).
   - Writes: support `?dry_run=true` (validate, return `needs_confirmation`, change nothing).
   - Return the same message for "missing" and "belongs to someone else" so existence is not leaked.
2. **Agent side** (`services/agent/clients/<service>.py`): a method that calls the endpoint with `internal_headers(ctx.patient_id)`. 4xx -> `ToolError(detail)`; network/5xx -> `ToolError("... unavailable ...")` so the agent degrades gracefully.
3. **Gateway**: add a `Route(...)` row in `services/gateway/routes.py` only if the website needs it too.
4. **Writes need confirmation**: the agent calls `confirmed=False` first, asks the user, and only calls `confirmed=True` after a deterministic yes (regex, never the LLM).

## Tests
- `tests/<service>/test_domain.py` rules, `test_api.py` HTTP contract (token required, identity required, errors).
- Agent tests use `tests/helpers.py` to bind the client to the REAL service app. Add a "service down" test.
