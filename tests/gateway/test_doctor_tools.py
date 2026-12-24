"""Doctor tools through the gateway: own availability, and records only for patients they have an appointment with."""
from datetime import datetime, timedelta

from tests.helpers import ADMIN, DOCTOR, PATIENT_A, PATIENT_AB, PATIENT_C, STAFF, make_stack


def when(days: int) -> str:
    return (datetime.now() + timedelta(days=days)).replace(hour=15, minute=30, second=0, microsecond=0).strftime("%Y-%m-%d %H:%M")


def test_doctor_manages_own_slots_through_the_gateway():
    s = make_stack()
    d = s.client(DOCTOR)
    sid = d.post("/doctor/slots", json={"start": when(20)}).json()["id"]
    assert sid in {x["id"] for x in s.client().get("/slots", params={"doctor_id": "doc-01"}).json()}    # public directory shows it
    assert d.delete(f"/doctor/slots/{sid}").status_code == 200
    assert d.post("/doctor/leave", json={"from_date": when(1)[:10], "to_date": when(3)[:10]}).status_code == 200


def test_other_roles_cannot_manage_slots():
    s = make_stack()
    for who in (PATIENT_A, STAFF, ADMIN):
        c = s.client(who)
        assert c.post("/doctor/slots", json={"start": when(20)}).status_code == 403
        assert c.post("/doctor/leave", json={"from_date": "2027-02-01", "to_date": "2027-02-02"}).status_code == 403
    assert s.client().post("/doctor/slots", json={"start": when(20)}).status_code == 401


def test_doctor_reads_records_only_of_a_patient_who_booked_with_them():
    s = make_stack()
    d = s.client(DOCTOR)
    assert d.get("/doctor/patients/patient-001/records").status_code == 403           # no appointment yet
    s.client(PATIENT_A).post("/appointments", json={"slot_id": "slot-101"})           # slot-101 is Dr Iyer's (doc-01)
    r = d.get("/doctor/patients/patient-001/records")
    assert r.status_code == 200 and {x["test"] for x in r.json()["labs"]} >= {"LDL cholesterol"}
    assert d.get("/doctor/patients/patient-002/records").status_code == 403           # a different patient: still no
    assert d.get("/doctor/patients/patient-003/records").status_code == 403


def test_other_roles_cannot_use_the_doctor_records_endpoints():
    s = make_stack()
    s.client(PATIENT_A).post("/appointments", json={"slot_id": "slot-101"})
    for who in (PATIENT_A, PATIENT_AB, STAFF, ADMIN):
        c = s.client(who)
        assert c.get("/doctor/patients/patient-001/records").status_code == 403
        assert c.post("/doctor/patients/patient-001/visits", json={"summary": "Seen today."}).status_code == 403
    assert s.client().get("/doctor/patients/patient-001/records").status_code == 401


def test_visit_note_is_signed_by_the_real_doctor_and_the_patient_sees_it():
    s = make_stack()
    s.client(PATIENT_C).post("/appointments", json={"slot_id": "slot-101"})
    d = s.client(DOCTOR)
    r = d.post("/doctor/patients/patient-003/visits", json={"summary": "Seen for a cough. Rest and review in a week.", "doctor": "Dr Fake"})
    assert r.status_code == 201 and r.json()["doctor"] == "Dr. Meera Iyer"            # a "doctor" field in the body is ignored
    mine = s.client(PATIENT_C).get("/records/visits").json()
    assert mine[0]["summary"].startswith("Seen for a cough") and mine[0]["doctor"] == "Dr. Meera Iyer"


def test_visit_note_needs_a_relationship_and_a_sane_summary():
    s = make_stack()
    d = s.client(DOCTOR)
    assert d.post("/doctor/patients/patient-003/visits", json={"summary": "Seen today."}).status_code == 403
    s.client(PATIENT_C).post("/appointments", json={"slot_id": "slot-101"})
    assert d.post("/doctor/patients/patient-003/visits", json={"summary": ""}).status_code == 422
    assert d.post("/doctor/patients/patient-003/visits", json={"summary": "x" * 401}).status_code == 422


def test_if_the_scheduling_system_is_down_doctor_record_access_fails_closed():
    import httpx
    from fastapi.testclient import TestClient
    from common.http import DOCTOR_HEADER, USER_ROLE_HEADER
    from services.records.lookup import AppointmentsLookup
    from services.records.main import create_app
    from services.records.store import Store
    from tests.helpers import INTERNAL

    def boom(request):
        raise httpx.ConnectError("down")
    app = create_app(Store(), AppointmentsLookup(http=httpx.Client(transport=httpx.MockTransport(boom), base_url="http://a")))
    c = TestClient(app, headers={**INTERNAL, USER_ROLE_HEADER: "doctor", DOCTOR_HEADER: "doc-01"})
    assert c.get("/doctor/patients/patient-001/records").status_code == 503
    assert c.post("/doctor/patients/patient-001/visits", json={"summary": "Seen today."}).status_code == 503
