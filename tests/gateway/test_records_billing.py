"""Records and billing through the gateway: who may call what, and what happens when a service is down."""
import httpx
from fastapi.testclient import TestClient

from services.gateway.main import create_app
from services.gateway.store import AuthStore
from tests.helpers import ADMIN, CSRF, DOCTOR, PATIENT_A, PATIENT_AB, PATIENT_C, STAFF, make_stack

PATIENT_PATHS = ["/records", "/records/labs", "/records/medications", "/records/allergies", "/records/visits",
                 "/invoices", "/insurance", "/billing/summary"]


def test_all_private_paths_need_sign_in():
    c = make_stack().client()
    for p in PATIENT_PATHS + ["/invoices/inv-1001", "/staff/invoices"]:
        assert c.get(p).status_code == 401, p


def test_patient_reads_only_their_own_data():
    s = make_stack()
    a, b = s.client(PATIENT_A), s.client(PATIENT_AB)
    assert {x["test"] for x in a.get("/records/labs").json()} >= {"LDL cholesterol"}
    assert {x["test"] for x in b.get("/records/labs").json()} == {"Vitamin D", "TSH"}
    assert a.get("/invoices/inv-1003").status_code == 404
    assert b.get("/invoices/inv-1003").status_code == 200
    assert s.client(PATIENT_C).get("/billing/summary").json()["balance_cents"] == 0


def test_staff_roles_cannot_read_patient_records_and_patients_cannot_use_staff_billing():
    s = make_stack()
    for who in (STAFF, ADMIN, DOCTOR):
        c = s.client(who)
        assert c.get("/records").status_code == 403 and c.get("/invoices").status_code == 403
    p = s.client(PATIENT_A)
    assert p.get("/staff/invoices").status_code == 403
    assert p.post("/staff/invoices", json={"patient_id": "patient-001", "description": "x", "amount_cents": 5}).status_code == 403
    assert s.client(DOCTOR).get("/staff/invoices").status_code == 403


def test_staff_invoice_list_has_patient_names_and_payments_flow():
    s = make_stack()
    c = s.client(STAFF)
    rows = c.get("/staff/invoices").json()
    assert {r["patient_name"] for r in rows} >= {"Test Patient A", "Test Patient AB"}
    r = c.post("/staff/invoices", json={"patient_id": "patient-003", "description": "Scan", "amount_cents": 90000})
    assert r.status_code == 201
    iid = r.json()["id"]
    assert c.post(f"/staff/invoices/{iid}/payments", json={"amount_cents": 90000, "method": "cash"}).json()["status"] == "paid"
    assert s.client(PATIENT_C).get("/invoices").json()[0]["status"] == "paid"
    assert s.client(ADMIN).get("/staff/invoices").status_code == 200


def test_csrf_header_required_for_staff_writes():
    s = make_stack()
    c = s.client(STAFF)
    bare = TestClient(s.app)
    bare.cookies.update(c.cookies)
    assert bare.post("/staff/invoices", json={"patient_id": "patient-003", "description": "x", "amount_cents": 5}).status_code == 403


def test_chat_answers_billing_and_records_questions():
    c = make_stack().client(PATIENT_A)
    assert "inv-1002" in c.post("/chat", json={"message": "how much do I owe"}).json()["reply"]
    assert "LDL" in c.post("/chat", json={"message": "show my lab results"}).json()["reply"]


def test_a_missing_or_down_service_is_a_safe_503():
    s = make_stack()
    app = create_app(appointments=s.app.state.clients["appointments"], agent=s.app.state.clients["agent"], auth_store=s.auth_store)
    c = TestClient(app, headers=CSRF)
    assert c.post("/auth/login", json={"email": PATIENT_A, "password": "PatientDemo#2026"}).status_code == 200
    assert c.get("/records").status_code == 503 and c.get("/invoices").status_code == 503
    assert c.get("/specialties").status_code == 200   # the rest keeps working

    def boom(request):
        raise httpx.ConnectError("down")
    app2 = create_app(appointments=s.app.state.clients["appointments"], agent=s.app.state.clients["agent"],
                      records=httpx.AsyncClient(transport=httpx.MockTransport(boom), base_url="http://r"),
                      billing=httpx.AsyncClient(transport=httpx.MockTransport(boom), base_url="http://b"), auth_store=s.auth_store)
    c2 = TestClient(app2, headers=CSRF)
    c2.post("/auth/login", json={"email": PATIENT_A, "password": "PatientDemo#2026"})
    r = c2.get("/records")
    assert r.status_code == 503 and "ConnectError" not in r.text
    assert c2.get("/invoices").status_code == 503
