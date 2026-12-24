---
name: mock-data
description: Use when creating or extending synthetic patient, appointment, record, or billing data for MediAssist dev and tests. Never use real PHI.
---

# Mock data

- Each service owns its seed data: `services/appointments/seed.json` (doctors, specialities, slots). Patient identities for the demo sign-in live in `services/gateway/demo_patients.json`.
- All data synthetic. Names/IDs obviously fake (`patient-001`, "Test Patient A"). Never copy real records.
- Keep a small fixed seed (5-10 patients) so tests are deterministic.
- Include edge cases: patient with no appointments, overdue invoice, allergy list, two patients with similar names (to test access isolation).
- Access data only through the owning service's `store.py` / `domain.py`; agents and the website reach it over HTTP.
