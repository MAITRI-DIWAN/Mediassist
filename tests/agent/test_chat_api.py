"""HTTP contract of the agent service (called by the gateway, never by browsers)."""
import pytest
from fastapi.testclient import TestClient

from common.http import INTERNAL_HEADER
from services.agent.main import create_app
from tests.helpers import INTERNAL, as_patient, make_bot


@pytest.fixture
def api():
    bot, store, _ = make_bot()
    return TestClient(create_app(bot=bot)), store


def chat(c, msg, patient="patient-001", sid=None):
    return c.post("/chat", json={"message": msg, "session_id": sid}, headers=as_patient(patient))


def test_health_open_chat_protected(api):
    c, _ = api
    assert c.get("/health").json() == {"service": "agent", "status": "ok"}
    assert c.post("/chat", json={"message": "hi"}).status_code == 401                                  # no token
    assert c.post("/chat", json={"message": "hi"}, headers={INTERNAL_HEADER: "bad"}).status_code == 401
    assert c.post("/chat", json={"message": "hi"}, headers=INTERNAL).status_code == 401                # no patient


def test_emergency_over_http(api):
    c, _ = api
    d = chat(c, "I have crushing chest pain").json()
    assert d["agent"] == "triage" and d["handoff_to_human"] is True and "emergency" in d["reply"].lower()


def test_booking_flow_keeps_session_state(api):
    c, _ = api
    d1 = chat(c, "book slot-101").json()
    assert d1["awaiting_confirmation"] is True
    d2 = chat(c, "yes", sid=d1["session_id"]).json()
    assert "Booked" in d2["reply"] and d2["awaiting_confirmation"] is False and d2["session_id"] == d1["session_id"]
    assert "slot-101" in chat(c, "what appointments do I have", sid=d1["session_id"]).json()["reply"]


def test_confirmation_without_session_does_nothing(api):
    c, _ = api
    assert "Booked" not in chat(c, "yes").json()["reply"]          # a new session has no pending action


def test_patient_isolation(api):
    c, _ = api
    assert "couldn't find" in chat(c, "cancel slot-103").json()["reply"]            # slot-103 is patient-002's
    assert "slot-103" in chat(c, "what appointments do I have", patient="patient-002").json()["reply"]


def test_session_cannot_be_reused_by_another_patient(api):
    c, _ = api
    sid = chat(c, "hello").json()["session_id"]
    assert chat(c, "what appointments do I have", patient="patient-002", sid=sid).status_code == 403


@pytest.mark.parametrize("payload", [{"message": ""}, {"message": "x" * 2001}, {"message": "   "}, {}])
def test_validation(api, payload):
    c, _ = api
    assert c.post("/chat", json=payload, headers=as_patient("patient-001")).status_code == 422


def test_unknown_session_id_starts_fresh_session(api):
    c, _ = api
    assert chat(c, "hello", sid="does-not-exist").json()["session_id"] != "does-not-exist"


def test_llm_outage_returns_200_with_handoff():
    class Boom:
        def structured(self, **kw):
            raise RuntimeError("down")
    bot, _, _ = make_bot(llm=Boom())
    r = chat(TestClient(create_app(bot=bot)), "hello")
    assert r.status_code == 200 and r.json()["handoff_to_human"] is True
