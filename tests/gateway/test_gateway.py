"""Gateway routing behaviour with the REAL agent and appointments apps behind it (in-process)."""
import httpx
import pytest
from fastapi.testclient import TestClient

from common.http import INTERNAL_HEADER, PATIENT_HEADER, REQUEST_ID_HEADER, USER_ID_HEADER, USER_ROLE_HEADER
from services.gateway.main import create_app
from services.gateway.store import AuthStore
from tests.helpers import ADMIN, CSRF, DEMO_USERS, PATIENT_A, PATIENT_AB, PATIENT_C, make_stack


@pytest.fixture
def stack():
    return make_stack()


# ---------------------------------------------------------------- public surface
def test_health_and_public_directory(stack):
    c = stack.client()
    assert c.get("/health").json() == {"service": "gateway", "status": "ok"}
    assert {s["key"] for s in c.get("/specialties").json()} >= {"cardiology"}
    assert c.get("/doctors", params={"specialty": "orthopedics"}).status_code == 200
    assert c.get("/doctors/doc-04").json()["slots"]
    assert c.get("/slots", params={"specialty": "cardiology"}).status_code == 200
    assert c.get("/health/services").status_code == 401                       # not public: it maps the system
    assert stack.client(PATIENT_A).get("/health/services").status_code == 403
    assert stack.client(ADMIN).get("/health/services").json() == {"gateway": "ok", "appointments": "ok", "agent": "ok", "records": "ok", "billing": "ok"}


def test_the_old_demo_sign_in_is_gone(stack):
    c = stack.client()
    assert c.get("/patients").status_code == 404
    assert c.get("/appointments", headers={"X-Demo-Patient": "patient-001"}).status_code == 401


def test_only_allow_listed_routes_exist(stack):
    c = stack.client()
    assert c.get("/internal/anything").status_code == 404
    assert c.delete("/doctors/doc-01").status_code == 405


# ---------------------------------------------------------------- features through the gateway (signed in)
def test_book_via_site_is_visible_to_the_ai_assistant_and_back(stack):
    c = stack.client(PATIENT_C)
    r = c.post("/appointments", json={"slot_id": "slot-301"})
    assert r.status_code == 201 and r.json()["status"] == "booked" and r.json()["slot"]["id"] == "slot-301"
    assert "slot-301" in c.post("/chat", json={"message": "what appointments do I have"}).json()["reply"]
    d1 = c.post("/chat", json={"message": "book slot-401"}).json()             # book through the assistant, see it on the site
    assert d1["awaiting_confirmation"]
    c.post("/chat", json={"message": "yes", "session_id": d1["session_id"]})
    assert {a["id"] for a in c.get("/appointments").json()} == {"slot-301", "slot-401"}
    assert stack.store.get_slot("slot-401")["booked_by"] == "patient-003"


def test_errors_are_passed_through_with_their_status(stack):
    c = stack.client(PATIENT_C)
    assert c.post("/appointments", json={"slot_id": "slot-103"}).status_code == 409
    assert c.post("/appointments", json={"slot_id": "nope"}).status_code == 404
    assert c.delete("/appointments/slot-103").status_code == 404                # someone else's
    a = stack.client(PATIENT_A)
    assert a.post("/appointments/slot-202/reschedule", json={"new_slot_id": "slot-201"}).json()["status"] == "rescheduled"


def test_chat_sessions_cannot_be_shared_between_accounts(stack):
    sid = stack.client(PATIENT_A).post("/chat", json={"message": "hello"}).json()["session_id"]
    assert stack.client(PATIENT_AB).post("/chat", json={"message": "hi", "session_id": sid}).status_code == 403


# ---------------------------------------------------------------- edge behaviour
def test_request_id_is_generated_echoed_and_validated(stack):
    c = stack.client()
    assert len(c.get("/doctors").headers[REQUEST_ID_HEADER]) >= 8
    assert c.get("/doctors", headers={REQUEST_ID_HEADER: "trace-12345678"}).headers[REQUEST_ID_HEADER] == "trace-12345678"
    assert c.get("/doctors", headers={REQUEST_ID_HEADER: "bad id with spaces!"}).headers[REQUEST_ID_HEADER] != "bad id with spaces!"


def test_oversized_body_rejected(stack):
    c = stack.client(PATIENT_A)
    r = c.post("/chat", content=b"x" * (65 * 1024), headers={"Content-Type": "application/json"})
    assert r.status_code == 413


def _gateway_with(handler, signed_in_as=PATIENT_A):
    """Gateway whose downstream services all answer via `handler` (a MockTransport function); optionally signed in."""
    mk = lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://svc")
    store = AuthStore()
    store.seed_demo_users()
    c = TestClient(create_app(appointments=mk(), agent=mk(), auth_store=store), headers=CSRF)
    if signed_in_as:
        assert c.post("/auth/login", json={"email": signed_in_as, "password": DEMO_USERS[signed_in_as]["password"]}).status_code == 200
    return c


def test_downstream_unreachable_is_503_with_generic_message():
    def refuse(request):
        raise httpx.ConnectError("refused")
    r = _gateway_with(refuse).get("/doctors")
    assert r.status_code == 503 and "temporarily unavailable" in r.json()["detail"]


def test_downstream_timeout_is_504():
    def slow(request):
        raise httpx.ReadTimeout("slow")
    assert _gateway_with(slow).post("/chat", json={"message": "hi"}).status_code == 504


def test_downstream_5xx_never_leaks_internals():
    def broken(request):
        return httpx.Response(500, json={"detail": "Traceback: db password=hunter2"})
    r = _gateway_with(broken).get("/doctors")
    assert r.status_code == 502 and "hunter2" not in r.text


def test_health_services_reports_down_services():
    def refuse(request):
        raise httpx.ConnectError("refused")
    assert _gateway_with(refuse, ADMIN).get("/health/services").json() == {"gateway": "ok", "appointments": "down", "agent": "down"}


def test_gateway_adds_internal_credentials_from_the_session_and_never_forwards_the_cookie():
    seen = {}

    def spy(request):
        seen.update(request.headers)
        return httpx.Response(200, json=[])
    _gateway_with(spy, PATIENT_AB).get("/appointments", headers={"X-Patient-Id": "patient-001", "X-User-Role": "admin"})
    assert seen[INTERNAL_HEADER.lower()]
    assert seen[PATIENT_HEADER.lower()] == "patient-002"          # from the session, not from what the client claimed
    assert seen[USER_ROLE_HEADER.lower()] == "patient" and seen[USER_ID_HEADER.lower()]
    assert "cookie" not in seen and "x-requested-by" not in seen


def test_public_routes_forward_no_identity_even_when_signed_in():
    seen = {}

    def spy(request):
        seen.update(request.headers)
        return httpx.Response(200, json=[])
    _gateway_with(spy, PATIENT_A).get("/doctors")
    assert PATIENT_HEADER.lower() not in seen and USER_ID_HEADER.lower() not in seen
