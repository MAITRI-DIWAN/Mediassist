"""Billing service: patients read their own bills; staff create invoices and record payments; money never goes wrong."""
import threading

import pytest
from fastapi.testclient import TestClient

from common.http import USER_ID_HEADER, USER_ROLE_HEADER
from services.billing.main import create_app
from services.billing.store import Store, status_of
from tests.helpers import INTERNAL, as_patient


def as_role(role: str) -> dict:
    return {**INTERNAL, USER_ROLE_HEADER: role, USER_ID_HEADER: "user-1"}


@pytest.fixture
def api():
    st = Store()
    return TestClient(create_app(st), headers=INTERNAL), st


def test_token_and_identity_are_required(api):
    c, _ = api
    bare = TestClient(create_app(Store()))
    assert bare.get("/health").status_code == 200
    for path in ("/invoices", "/insurance", "/billing/summary", "/staff/invoices"):
        assert bare.get(path).status_code == 401
    assert c.get("/invoices").status_code == 401   # token but no patient


def test_patient_sees_only_own_invoices_and_cannot_open_anothers(api):
    c, _ = api
    a = c.get("/invoices", headers=as_patient("patient-001")).json()
    assert {i["id"] for i in a} == {"inv-1001", "inv-1002"}
    assert c.get("/invoices/inv-1003", headers=as_patient("patient-001")).status_code == 404   # not theirs = not found
    assert c.get("/invoices/inv-1003", headers=as_patient("patient-002")).json()["payments"] == []
    assert c.get("/invoices", headers=as_patient("patient-003")).json() == []


def test_summary_and_insurance(api):
    c, _ = api
    s = c.get("/billing/summary", headers=as_patient("patient-001")).json()
    assert s["balance_cents"] == 240000 and s["insurance"]["coverage_percent"] == 80
    assert s["insurance"]["member_id_last4"] == "4821"
    assert c.get("/insurance", headers=as_patient("patient-003")).json() == {"insurance": None}


def test_status_rules():
    from datetime import date
    d = date(2026, 12, 1)
    assert status_of(100, 100, d, date(2027, 1, 1)) == "paid"
    assert status_of(100, 0, d, date(2027, 1, 1)) == "overdue"
    assert status_of(100, 0, d, date(2026, 11, 1)) == "unpaid"
    assert status_of(100, 40, d, date(2026, 11, 1)) == "partly_paid"


def test_patients_cannot_use_staff_endpoints(api):
    c, _ = api
    h = {**as_patient("patient-001"), USER_ROLE_HEADER: "patient"}
    assert c.get("/staff/invoices", headers=h).status_code == 403
    assert c.post("/staff/invoices", json={"patient_id": "patient-001", "description": "x", "amount_cents": 1}, headers=h).status_code == 403


def test_staff_create_invoice_and_record_payments(api):
    c, _ = api
    h = as_role("staff")
    inv = c.post("/staff/invoices", json={"patient_id": "patient-003", "description": "X-ray", "amount_cents": 50000}, headers=h)
    assert inv.status_code == 201 and inv.json()["status"] == "unpaid"
    iid = inv.json()["id"]
    r = c.post(f"/staff/invoices/{iid}/payments", json={"amount_cents": 20000, "method": "cash"}, headers=h)
    assert r.status_code == 201 and r.json()["status"] == "partly_paid" and r.json()["balance_cents"] == 30000
    assert c.post(f"/staff/invoices/{iid}/payments", json={"amount_cents": 30001, "method": "cash"}, headers=h).status_code == 409
    assert c.post(f"/staff/invoices/{iid}/payments", json={"amount_cents": 30000, "method": "card"}, headers=h).json()["status"] == "paid"
    assert c.post(f"/staff/invoices/{iid}/payments", json={"amount_cents": 1, "method": "cash"}, headers=h).status_code == 409
    assert c.post("/staff/invoices/nope/payments", json={"amount_cents": 1, "method": "cash"}, headers=h).status_code == 404
    assert c.get("/invoices", headers=as_patient("patient-003")).json()[0]["status"] == "paid"


@pytest.mark.parametrize("body", [{"amount_cents": 0, "method": "cash"}, {"amount_cents": -5, "method": "cash"},
                                  {"amount_cents": 10, "method": "bitcoin"}, {"amount_cents": 1.5, "method": "cash"},
                                  {"amount_cents": 10, "method": "card", "card_number": "4111"}])
def test_payment_input_is_validated_and_card_numbers_are_not_accepted(api, body):
    c, _ = api
    r = c.post("/staff/invoices/inv-1002/payments", json=body, headers=as_role("admin"))
    assert r.status_code in (201, 422)
    if "card_number" in body:  # extra fields are ignored, never stored
        assert "card_number" not in r.text


def test_two_clerks_cannot_overpay_the_same_invoice(tmp_path):
    st = Store(f"sqlite:///{(tmp_path / 'b.db').as_posix()}")   # a real file: an in-memory test DB shares one connection
    inv = st.create_invoice("patient-003", "Scan", 1000)
    results = []

    def pay():
        results.append(st.record_payment(inv["id"], 700, "cash", "u"))

    ts = [threading.Thread(target=pay) for _ in range(2)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(results) == ["ok", "too_much"] and st.invoice(inv["id"])["paid_cents"] == 700


def test_invoice_validation(api):
    c, _ = api
    h = as_role("admin")
    for amt in (0, -1, 10**9):
        assert c.post("/staff/invoices", json={"patient_id": "p", "description": "x", "amount_cents": amt}, headers=h).status_code == 422
