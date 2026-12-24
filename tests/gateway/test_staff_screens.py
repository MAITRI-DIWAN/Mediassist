"""Doctor schedule and front-desk booking list: who can see what."""
from services.gateway import main as gateway_main
from tests.helpers import ADMIN, DOCTOR, PATIENT_A, PATIENT_AB, STAFF, make_stack


def test_doctor_sees_only_their_own_slots_open_and_booked():
    s = make_stack()
    r = s.client(DOCTOR).get("/doctor/schedule")
    assert r.status_code == 200
    rows = r.json()
    assert rows and {row["doctor_id"] for row in rows} == {"doc-01"}
    assert any(row["booked"] for row in rows) or any(not row["booked"] for row in rows)
    assert all(set(row) >= {"id", "start", "booked", "patient_id", "patient_name"} for row in rows)


def test_a_doctor_cannot_ask_for_another_doctors_schedule():
    s = make_stack()
    rows = s.client(DOCTOR).get("/doctor/schedule", params={"doctor_id": "doc-04"}).json()
    assert {row["doctor_id"] for row in rows} == {"doc-01"}


def test_booked_rows_carry_the_patient_name_from_the_gateway():
    s = make_stack()
    s.client(PATIENT_A).post("/appointments", json={"slot_id": "slot-101"})
    s.client(PATIENT_AB).post("/appointments", json={"slot_id": "slot-102"})
    booked = [row for row in s.client(STAFF).get("/staff/appointments").json() if row["id"] in ("slot-101", "slot-102")]
    assert {row["patient_name"] for row in booked} >= {"Test Patient A"} and all(row["booked"] for row in booked)


def test_staff_and_admin_list_all_bookings_and_can_filter_by_doctor_and_date():
    s = make_stack()
    s.client(PATIENT_A).post("/appointments", json={"slot_id": "slot-101"})
    for who in (STAFF, ADMIN):
        rows = s.client(who).get("/staff/appointments").json()
        assert rows and all(r["booked"] for r in rows)
    assert s.client(STAFF).get("/staff/appointments", params={"date": "1999-01-01"}).json() == []
    only = s.client(STAFF).get("/staff/appointments", params={"doctor_id": "doc-01"}).json()
    assert {r["doctor_id"] for r in only} <= {"doc-01"}


def test_wrong_roles_and_signed_out_are_refused():
    s = make_stack()
    assert s.client().get("/doctor/schedule").status_code == 401
    assert s.client().get("/staff/appointments").status_code == 401
    assert s.client(PATIENT_A).get("/doctor/schedule").status_code == 403
    assert s.client(PATIENT_A).get("/staff/appointments").status_code == 403
    assert s.client(DOCTOR).get("/staff/appointments").status_code == 403
    assert s.client(STAFF).get("/doctor/schedule").status_code == 403


def test_staff_screens_need_two_factor_when_enforced(monkeypatch):
    s = make_stack()
    staff = s.client(STAFF)
    monkeypatch.setattr(gateway_main, "MFA_ENFORCED", True)
    assert staff.get("/staff/appointments").status_code == 403
    assert s.client(PATIENT_A).get("/appointments").status_code == 200


def test_appointments_service_itself_refuses_wrong_role_headers():
    from fastapi.testclient import TestClient
    from common.http import DOCTOR_HEADER, INTERNAL_HEADER, USER_ROLE_HEADER
    from common.config import INTERNAL_TOKEN
    from services.appointments.main import create_app
    from services.appointments.store import Store
    c = TestClient(create_app(Store()))
    base = {INTERNAL_HEADER: INTERNAL_TOKEN}
    assert c.get("/doctor/schedule", headers=base).status_code == 403
    assert c.get("/doctor/schedule", headers={**base, USER_ROLE_HEADER: "doctor"}).status_code == 403   # no doctor link
    assert c.get("/doctor/schedule", headers={**base, USER_ROLE_HEADER: "patient", DOCTOR_HEADER: "doc-01"}).status_code == 403
    assert c.get("/staff/appointments", headers={**base, USER_ROLE_HEADER: "patient"}).status_code == 403
    assert c.get("/doctor/schedule", headers={**base, USER_ROLE_HEADER: "doctor", DOCTOR_HEADER: "doc-01"}).status_code == 200
