"""HTTP contract of the appointments service."""
import pytest
from fastapi.testclient import TestClient

from common.http import INTERNAL_HEADER
from services.appointments.main import create_app
from services.appointments.store import Store
from tests.helpers import INTERNAL, as_patient


@pytest.fixture
def api():
    store = Store()
    return TestClient(create_app(store), headers=INTERNAL), store


def test_health_is_open_but_everything_else_needs_the_internal_token():
    c = TestClient(create_app(Store()))
    assert c.get("/health").json() == {"service": "appointments", "status": "ok"}
    for path in ("/specialties", "/doctors", "/slots", "/appointments"):
        assert c.get(path).status_code == 401
    assert c.get("/specialties", headers={INTERNAL_HEADER: "wrong"}).status_code == 401


def test_directory(api):
    c, _ = api
    specs = c.get("/specialties").json()
    assert {s["key"] for s in specs} >= {"cardiology", "orthopedics"} and all("doctor_count" in s for s in specs)
    docs = c.get("/doctors", params={"specialty": "orthopedics"}).json()
    assert {d["id"] for d in docs} == {"doc-05", "doc-06"} and docs[0]["next_available"]["start"]
    assert [d["id"] for d in c.get("/doctors", params={"q": "migraine"}).json()] == ["doc-08"]
    d = c.get("/doctors/doc-04").json()
    assert [s["id"] for s in d["slots"]] == ["slot-301", "slot-302", "slot-303"]
    assert c.get("/doctors/nope").status_code == 404


def test_slots_filter_and_exclude_booked(api):
    c, _ = api
    ids = {s["id"] for s in c.get("/slots", params={"specialty": "cardiology"}).json()}
    assert "slot-201" in ids and "slot-202" not in ids


def test_bookings_require_patient_identity(api):
    c, _ = api
    assert c.get("/appointments").status_code == 401
    assert c.post("/appointments", json={"slot_id": "slot-301"}).status_code == 401


def test_book_dry_run_then_real_then_cancel(api):
    c, store = api
    h = as_patient("patient-003")
    r = c.post("/appointments", json={"slot_id": "slot-301"}, params={"dry_run": True}, headers=h)
    assert r.status_code == 200 and r.json()["status"] == "needs_confirmation"
    assert store.get_slot("slot-301")["booked_by"] is None                     # preview wrote nothing
    r = c.post("/appointments", json={"slot_id": "slot-301"}, headers=h)
    assert r.status_code == 201 and r.json() == {"status": "booked", "slot": r.json()["slot"]} and r.json()["slot"]["id"] == "slot-301"
    assert [a["id"] for a in c.get("/appointments", headers=h).json()] == ["slot-301"]
    assert "slot-301" not in {s["id"] for s in c.get("/slots").json()}
    assert c.delete("/appointments/slot-301", headers=h).json()["status"] == "cancelled"
    assert c.get("/appointments", headers=h).json() == []


def test_booking_errors(api):
    c, _ = api
    h = as_patient("patient-003")
    assert c.post("/appointments", json={"slot_id": "slot-103"}, headers=h).status_code == 409   # taken
    assert c.post("/appointments", json={"slot_id": "nope"}, headers=h).status_code == 404
    assert c.post("/appointments", json={}, headers=h).status_code == 422
    assert c.delete("/appointments/slot-103", headers=h).status_code == 404   # someone else's: not found


def test_reschedule_endpoint(api):
    c, store = api
    h = as_patient("patient-001")
    r = c.post("/appointments/slot-202/reschedule", json={"new_slot_id": "slot-201"}, params={"dry_run": True}, headers=h)
    assert r.json()["status"] == "needs_confirmation" and store.get_slot("slot-202")["booked_by"] == "patient-001"
    r = c.post("/appointments/slot-202/reschedule", json={"new_slot_id": "slot-201"}, headers=h)
    assert r.status_code == 200 and r.json()["status"] == "rescheduled" and r.json()["from"]["id"] == "slot-202"
