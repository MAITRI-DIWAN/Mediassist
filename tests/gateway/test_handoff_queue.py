"""The staff queue of conversations the assistant handed to a person."""
import time

import pytest

from common import mailer
from services.gateway import handoff
from tests.helpers import ADMIN, DOCTOR, PATIENT_A, PATIENT_AB, PATIENT_C, STAFF, make_stack

EMERGENCY = "I have severe chest pain"


@pytest.fixture
def stack():
    return make_stack()


def test_an_emergency_chat_creates_one_case_with_a_fixed_reason_and_no_message_text(stack):
    r = stack.client(PATIENT_A).post("/chat", json={"message": EMERGENCY})
    assert r.json()["handoff_to_human"]
    cases = stack.client(STAFF).get("/staff/handoffs").json()
    assert len(cases) == 1
    c = cases[0]
    assert c["kind"] == "emergency" and c["status"] == "open" and c["patient_name"] == "Test Patient A"
    assert c["patient_email"] == PATIENT_A and "chest" in c["reason"].lower()
    assert "severe" not in str(c).lower()      # what the patient wrote is never stored


def test_repeated_alerts_fold_into_the_open_case(stack):
    p = stack.client(PATIENT_A)
    sid = p.post("/chat", json={"message": EMERGENCY}).json()["session_id"]
    p.post("/chat", json={"message": "the chest pain is getting worse", "session_id": sid})
    p.post("/chat", json={"message": EMERGENCY})
    cases = stack.client(STAFF).get("/staff/handoffs").json()
    assert len(cases) == 1 and cases[0]["alert_count"] >= 2


def test_ordinary_chats_create_nothing(stack):
    stack.client(PATIENT_A).post("/chat", json={"message": "hello"})
    stack.client(PATIENT_A).post("/chat", json={"message": "how much do I owe"})
    assert stack.client(STAFF).get("/staff/handoffs").json() == []


def test_emergencies_come_first_then_oldest(stack):
    stack.auth_store.record_handoff("patient-002", "other", "x", "orchestrator")
    stack.auth_store.record_handoff("patient-003", "technical", "y", "orchestrator")
    stack.client(PATIENT_A).post("/chat", json={"message": EMERGENCY})
    kinds = [c["kind"] for c in stack.client(STAFF).get("/staff/handoffs").json()]
    assert kinds == ["emergency", "other", "technical"]


def test_only_staff_and_admin_can_see_or_change_the_queue(stack):
    stack.client(PATIENT_A).post("/chat", json={"message": EMERGENCY})
    cid = stack.client(STAFF).get("/staff/handoffs").json()[0]["id"]
    anon = stack.client()
    assert anon.get("/staff/handoffs").status_code == 401
    for who in (PATIENT_AB, DOCTOR):
        c = stack.client(who)
        assert c.get("/staff/handoffs").status_code == 403
        assert c.post(f"/staff/handoffs/{cid}/claim").status_code == 403
    assert stack.client(ADMIN).get("/staff/handoffs").status_code == 200


def test_claim_then_resolve_and_the_history_view(stack):
    stack.client(PATIENT_A).post("/chat", json={"message": EMERGENCY})
    staff = stack.client(STAFF)
    cid = staff.get("/staff/handoffs").json()[0]["id"]
    assert staff.post(f"/staff/handoffs/{cid}/claim").status_code == 200
    assert staff.get("/staff/handoffs").json()[0]["status"] == "claimed"
    r = staff.post(f"/staff/handoffs/{cid}/resolve", json={"outcome": "reached_patient", "note": "Called, ambulance sent."})
    assert r.status_code == 200
    assert staff.get("/staff/handoffs").json() == []
    done = staff.get("/staff/handoffs", params={"status": "resolved"}).json()
    assert done[0]["outcome"] == "reached_patient" and done[0]["note"] == "Called, ambulance sent."
    assert staff.post(f"/staff/handoffs/{cid}/resolve", json={"outcome": "not_needed"}).status_code == 409
    # a new emergency after resolution is a NEW case
    stack.client(PATIENT_A).post("/chat", json={"message": EMERGENCY})
    assert len(staff.get("/staff/handoffs").json()) == 1


def test_one_person_cannot_take_a_case_someone_else_holds(stack):
    stack.client(PATIENT_A).post("/chat", json={"message": EMERGENCY})
    staff, admin = stack.client(STAFF), stack.client(ADMIN)
    cid = staff.get("/staff/handoffs").json()[0]["id"]
    assert staff.post(f"/staff/handoffs/{cid}/claim").status_code == 200
    assert admin.post(f"/staff/handoffs/{cid}/claim").status_code == 409          # already taken
    assert admin.post(f"/staff/handoffs/{cid}/resolve", json={"outcome": "not_needed"}).status_code == 200   # admins may close it


def test_inputs_are_validated_and_unknown_cases_404(stack):
    staff = stack.client(STAFF)
    assert staff.post("/staff/handoffs/nope/claim").status_code == 404
    assert staff.post("/staff/handoffs/nope/resolve", json={"outcome": "not_needed"}).status_code == 404
    stack.auth_store.record_handoff("patient-003", "other", "x", "orchestrator")
    cid = staff.get("/staff/handoffs").json()[0]["id"]
    assert staff.post(f"/staff/handoffs/{cid}/resolve", json={"outcome": "made-up"}).status_code == 422
    assert staff.post(f"/staff/handoffs/{cid}/resolve", json={"outcome": "not_needed", "note": "x" * 301}).status_code == 422
    assert staff.get("/staff/handoffs", params={"status": "bogus"}).status_code == 422


def test_writes_need_the_csrf_header(stack):
    stack.auth_store.record_handoff("patient-003", "other", "x", "orchestrator")
    staff = stack.client(STAFF)
    cid = staff.get("/staff/handoffs").json()[0]["id"]
    from fastapi.testclient import TestClient
    bare = TestClient(stack.app)
    bare.cookies.update(staff.cookies)
    assert bare.post(f"/staff/handoffs/{cid}/claim").status_code == 403


def test_classification_uses_only_structured_fields():
    assert handoff.classify("triage", {"urgency": "emergency", "red_flags": ["chest_pain"]}) == ("emergency", "Possible emergency: chest pain")
    assert handoff.classify("triage", {"urgency": "emergency"})[0] == "emergency"
    assert handoff.classify("orchestrator", {"error": "RuntimeError"})[0] == "technical"
    assert handoff.classify("triage", {"needs_human": True, "urgency": "urgent"})[0] == "clinical"
    assert handoff.classify("orchestrator", {"intent": "x", "available": False})[0] == "other"
    assert handoff.classify("triage", {})[0] == "other"


def test_a_new_emergency_sends_a_heads_up_mail_without_patient_details(stack, monkeypatch):
    monkeypatch.setattr(handoff, "HANDOFF_ALERT_EMAIL", "frontdesk@hospital.test")
    mailer.sent.clear()
    stack.client(PATIENT_A).post("/chat", json={"message": EMERGENCY})
    stack.client(PATIENT_A).post("/chat", json={"message": EMERGENCY})   # repeat: no second mail
    for _ in range(50):
        if mailer.sent:
            break
        time.sleep(0.05)
    assert len(mailer.sent) == 1
    m = mailer.sent[0]
    assert m["to"] == "frontdesk@hospital.test" and "Test Patient" not in m["body"] and PATIENT_A not in m["body"]
    assert "/staff/handoffs" in m["body"]


def test_a_queue_failure_never_breaks_the_patients_answer(stack, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("db down")
    monkeypatch.setattr(stack.auth_store, "record_handoff", boom)
    r = stack.client(PATIENT_A).post("/chat", json={"message": EMERGENCY})
    assert r.status_code == 200 and r.json()["handoff_to_human"]
