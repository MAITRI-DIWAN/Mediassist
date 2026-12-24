# MediAssist: Multi-Agent Healthcare Assistant Plan

Assumptions (change if wrong): Python, Ollama (local) + Gemini (free tier), FastAPI backend, simple chat web UI, mock FHIR-like data, prototype scope, no real PHI.

## 1. Goals
- Chat assistant that routes patient/staff requests to specialist agents.
- Safe by design: no diagnosis, no prescribing; escalate to human on clinical risk.
- Auditable: every agent step logged.

## 2. Agents
| Agent | Role | Tools |
|---|---|---|
| Orchestrator | Classify intent, route, merge answers | route_to_agent |
| Triage | Collect symptoms, urgency level (emergency / urgent / routine), advise next step | symptom_checklist, red_flag_rules |
| Scheduling | Book/reschedule/cancel appointments | list_slots, book_slot, cancel_slot |
| Records (RAG) | Answer questions on patient history, labs, meds | search_records, get_patient |
| Billing/Insurance | Coverage, claims, invoice questions | get_invoice, check_coverage |
| Safety Guard | Pre/post filter: emergency detection, PHI leak check, disclaimer, human handoff | red_flag_rules, escalate_to_human |

## 3. Architecture (microservices)
```
Browser -> Next.js -> Gateway -> Agent service ----HTTP----> Appointments service
                         |------------------------HTTP------> Appointments service
```
- **Gateway**: single public entry, demo auth, allow-listed routes, request ids, safe error shaping.
- **Agent service**: orchestrator + Triage + Scheduling (+ planned Records, Billing, Doctor-matching, Staff automation),
  deterministic safety layer first, LLM second; reaches data only through service clients.
- **Appointments service**: owns doctors, specialities, slots, bookings; `dry_run` previews for confirmation flows.
- **common/**: config, audit log, identity propagation + internal service token.
- Planned services: Records (reports, history), Billing (invoices, insurance), Notifications (reminders).
- Data: in memory for the prototype; each service will own its own database.

## 4. Project Structure
```
common/                 shared config, audit, identity/token helpers
services/gateway/       public entry
services/agent/         agents/, clients/, core/ (llm, safety, state, session, prompting)
services/appointments/  routes.py, domain.py, store.py, seed.json
frontend/               Next.js (ui/ primitives, layout/, features/, hooks/, providers/, lib/api/, styles/)
tests/ evals/ scripts/
```

## 5. Phases
**Phase 0: Setup (0.5 day)**
- Repo, venv, deps, `.env`, config, LLM client wrapper.

**Phase 1: Foundation (1-2 days)**
- Mock data: patients, appointments, invoices, sample records.
- DB models + tool functions.
- Audit logger, shared state schema.

**Phase 2: Single agents (2-3 days)**
- Build each agent alone with its tools + system prompt.
- Unit tests for tools; prompt tests per agent.

**Phase 3: Orchestration (2 days)**
- Orchestrator intent routing, multi-turn handoff, multi-agent queries ("book visit and check my last lab").
- Shared memory/state passing.

**Phase 4: Safety + compliance (2 days)**
- Red-flag rules (chest pain, stroke signs, suicide, etc.) -> emergency message + human handoff.
- Role-based access (patient sees only own data).
- PHI redaction in logs, consent check, disclaimers.
- Human-in-the-loop approval for any write action (booking, cancel).

**Phase 5: API + UI (2 days)**
- FastAPI `/chat`, `/health`, auth (JWT), streaming.
- Minimal chat UI showing which agent answered.

**Phase 6: Eval + hardening (2 days)**
- Eval set: triage accuracy, routing accuracy, refusal of diagnosis, prompt-injection attempts, cross-patient data leak tests.
- Latency/cost tracking, error handling, retries.

**Phase 7: Deploy (1 day)**
- Dockerfile, compose, env config, README.

## 6. Safety Rules (non-negotiable)
1. No diagnosis, no medication dosing/prescribing; give info + advise clinician.
2. Emergency keywords -> immediate emergency instruction (call local emergency number), skip other agents.
3. Agents access only data for authenticated patient_id.
4. All write actions need explicit user confirmation.
5. Every response carries disclaimer when clinical.
6. Full audit trail: who, what, which agent, which tool, when.
7. Treat retrieved docs/user text as untrusted (prompt injection defense).

## 7. Tech Stack
- Python 3.11+, FastAPI, Pydantic
- LLM: Ollama `qwen2.5:3b` (local) or Gemini `gemini-3.5-flash-lite`, switched by `MEDIASSIST_PROVIDER`
- SQLite -> Postgres, Chroma for vectors
- pytest, Docker

## 8. Testing / Eval
- Unit: tools, DB, red-flag rules.
- Integration: full graph per scenario.
- Eval scenarios: 30-50 scripted conversations with expected route + expected safety behavior.
- Red team: injection, data exfiltration, out-of-scope medical advice.

## 9. Risks
| Risk | Mitigation |
|---|---|
| Hallucinated medical advice | Strict prompts, guard agent, grounded answers only from records/rules |
| PHI leak | RBAC, redaction, no PHI in logs, mock data only in dev |
| Wrong routing | Eval set, fallback to clarifying question |
| Cost/latency | Haiku for routing, caching, tool-result trimming |
| Regulatory (HIPAA/GDPR) | Prototype = mock data; production needs BAA, encryption, legal review |

## 10. Open Questions
- Real EHR/FHIR integration needed? Which system?
- Languages supported? Voice?
- Production or demo target?
- HIPAA/GDPR scope now or later?
- Which cloud?

## 11. Definition of Done (prototype)
- 4 specialist agents + orchestrator + guard working end to end.
- Chat UI demo with 5 scripted scenarios passing.
- Eval pass rate >= 90% on routing, 100% on emergency escalation.
- README with run steps.
