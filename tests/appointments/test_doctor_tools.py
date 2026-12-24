"""A doctor opens and closes their own slots and takes leave. Never anyone else's."""
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from common.http import DOCTOR_HEADER, USER_ROLE_HEADER
from services.appointments.main import create_app
from services.appointments.store import Store
from tests.helpers import INTERNAL, as_patient


def as_doctor(doctor_id="doc-01") -> dict:
    return {**INTERNAL, USER_ROLE_HEADER: "doctor", DOCTOR_HEADER: doctor_id}


def when(days: int, hour=9, minute=0) -> str:
    return (datetime.now() + timedelta(days=days)).replace(hour=hour, minute=minute, second=0, microsecond=0).strftime("%Y-%m-%d %H:%M")


@pytest.fixture
def api():
    store = Store()
    return TestClient(create_app(store), headers=INTERNAL), store


def test_add_slot_appears_for_patients_and_in_the_doctors_schedule(api):
    c, _ = api
    r = c.post("/doctor/slots", json={"start": when(10)}, headers=as_doctor())
    assert r.status_code == 201 and r.json()["doctor_id"] == "doc-01" and not r.json()["booked"]
    sid = r.json()["id"]
    assert sid in {s["id"] for s in c.get("/slots", params={"doctor_id": "doc-01"}).json()}
    assert sid in {s["id"] for s in c.get("/doctor/schedule", headers=as_doctor()).json()}


@pytest.mark.parametrize("start,code", [("2020-01-01 09:00", 422), ("tomorrow", 422), (when(10, 9, 7), 422), (when(400), 422)])
def test_bad_slot_times_are_refused(api, start, code):
    c, _ = api
    assert c.post("/doctor/slots", json={"start": start}, headers=as_doctor()).status_code == code


def test_a_doctor_cannot_double_open_the_same_time(api):
    c, _ = api
    assert c.post("/doctor/slots", json={"start": when(12)}, headers=as_doctor()).status_code == 201
    assert c.post("/doctor/slots", json={"start": when(12)}, headers=as_doctor()).status_code == 409
    assert c.post("/doctor/slots", json={"start": when(12)}, headers=as_doctor("doc-02")).status_code == 201  # another doctor: fine


def test_only_doctors_with_a_linked_doctor_record_can_use_these(api):
    c, _ = api
    body = {"start": when(10)}
    assert c.post("/doctor/slots", json=body).status_code == 403
    assert c.post("/doctor/slots", json=body, headers={**INTERNAL, USER_ROLE_HEADER: "staff"}).status_code == 403
    assert c.post("/doctor/slots", json=body, headers=as_patient("patient-001")).status_code == 403
    assert c.post("/doctor/slots", json=body, headers={**INTERNAL, USER_ROLE_HEADER: "doctor"}).status_code == 403  # no doctor id


def test_remove_an_open_slot_but_never_a_booked_or_someone_elses(api):
    c, store = api
    sid = c.post("/doctor/slots", json={"start": when(11)}, headers=as_doctor()).json()["id"]
    assert c.delete(f"/doctor/slots/{sid}", headers=as_doctor("doc-02")).status_code == 404     # not theirs
    assert c.delete(f"/doctor/slots/{sid}", headers=as_doctor()).status_code == 200
    assert c.delete(f"/doctor/slots/{sid}", headers=as_doctor()).status_code == 404
    booked = next(s for s in store.slots() if s["booked_by"])
    r = c.delete(f"/doctor/slots/{booked['id']}", headers=as_doctor(booked["doctor_id"]))
    assert r.status_code == 409 and store.get_slot(booked["id"]) is not None


def test_leave_removes_open_slots_and_reports_booked_ones(api):
    c, store = api
    doc = next(s["doctor_id"] for s in store.slots() if s["booked_by"])           # a doctor who has a booked slot
    mine = [s for s in store.slots() if s["doctor_id"] == doc]
    days = sorted({s["start"][:10] for s in mine})
    first, last = days[0], days[-1]
    r = c.post("/doctor/leave", json={"from_date": first, "to_date": last}, headers=as_doctor(doc))
    assert r.status_code == 200
    body = r.json()
    assert body["removed_open_slots"] == len([s for s in mine if not s["booked_by"]])
    assert {s["id"] for s in body["still_booked"]} == {s["id"] for s in mine if s["booked_by"]}
    assert all(s["booked_by"] for s in store.slots() if s["doctor_id"] == doc)
    others = [s for s in store.slots() if s["doctor_id"] != doc]
    assert others                                                                           # other doctors untouched


def test_leave_validation(api):
    c, _ = api
    h = as_doctor()
    assert c.post("/doctor/leave", json={"from_date": "2027-02-10", "to_date": "2027-02-01"}, headers=h).status_code == 422
    assert c.post("/doctor/leave", json={"from_date": "nope", "to_date": "2027-02-01"}, headers=h).status_code == 422
    assert c.post("/doctor/leave", json={"from_date": "2027-01-01", "to_date": "2027-06-01"}, headers=h).status_code == 422
    assert c.post("/doctor/leave", json={"from_date": "2020-01-01", "to_date": "2020-01-05"}, headers=h).status_code == 422


def test_relationship_endpoint_needs_the_token_and_answers_truthfully(api):
    c, store = api
    booked = next(s for s in store.slots() if s["booked_by"])
    q = {"doctor_id": booked["doctor_id"], "patient_id": booked["booked_by"]}
    assert c.get("/internal/relationship", params=q).json() == {"has_relationship": True}
    assert c.get("/internal/relationship", params={**q, "patient_id": "patient-999"}).json() == {"has_relationship": False}
    assert TestClient(create_app(Store())).get("/internal/relationship", params=q).status_code == 401
