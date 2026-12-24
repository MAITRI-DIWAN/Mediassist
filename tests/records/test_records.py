"""Records service: read-only, one patient at a time, internal token required."""
import pytest
from fastapi.testclient import TestClient

from services.records.main import create_app
from services.records.store import Store
from tests.helpers import INTERNAL, as_patient


@pytest.fixture
def c():
    return TestClient(create_app(Store()), headers=INTERNAL)


def test_everything_but_health_needs_the_internal_token():
    bare = TestClient(create_app(Store()))
    assert bare.get("/health").json() == {"service": "records", "status": "ok"}
    for path in ("/records", "/records/labs", "/records/medications", "/records/allergies", "/records/visits"):
        assert bare.get(path).status_code == 401


def test_a_patient_identity_is_required(c):
    assert c.get("/records").status_code == 401


def test_each_patient_sees_only_their_own_records(c):
    a = c.get("/records", headers=as_patient("patient-001")).json()
    b = c.get("/records", headers=as_patient("patient-002")).json()
    assert {r["test"] for r in a["labs"]} == {"Hemoglobin", "LDL cholesterol", "HbA1c"}
    assert {r["test"] for r in b["labs"]} == {"Vitamin D", "TSH"}
    assert [m["name"] for m in a["medications"]] == ["Atorvastatin", "Cetirizine"]
    assert a["allergies"][0]["substance"] == "Penicillin" and b["allergies"][0]["substance"] == "Peanuts"
    assert c.get("/records", headers=as_patient("patient-003")).json() == {"labs": [], "medications": [], "allergies": [], "visits": []}


def test_the_patient_cannot_pick_another_patient_through_the_query_string(c):
    r = c.get("/records/labs", params={"patient_id": "patient-002"}, headers=as_patient("patient-001")).json()
    assert {x["test"] for x in r} == {"Hemoglobin", "LDL cholesterol", "HbA1c"}


def test_sections(c):
    h = as_patient("patient-001")
    assert c.get("/records/labs", headers=h).json()[0]["date"] == "2026-11-12"
    assert c.get("/records/visits", headers=h).json()[0]["doctor"] == "Dr. Meera Iyer"
    assert c.get("/records/allergies", headers=h).json()[0]["severity"] == "moderate"
    assert c.get("/records/medications", headers=h).json()[0]["active"] is True


def test_no_write_endpoints(c):
    assert c.post("/records", json={}, headers=as_patient("patient-001")).status_code == 405
    assert c.delete("/records/labs", headers=as_patient("patient-001")).status_code == 405


def test_production_starts_empty(monkeypatch):
    import services.records.store as m
    monkeypatch.setattr(m, "IS_DEV", False)
    assert Store().labs("patient-001") == []
