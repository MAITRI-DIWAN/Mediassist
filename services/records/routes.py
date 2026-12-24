"""HTTP API of the records service. Read-only for patients: the patient id comes from the gateway, never from the URL."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from common.audit import audit
from common.http import require_doctor, require_internal, require_patient, require_staff_role
from services.records.lookup import AppointmentsLookup, LookupUnavailable
from services.records.store import Store

router = APIRouter(dependencies=[Depends(require_internal)])


def get_store(request: Request) -> Store:
    return request.app.state.store


def get_lookup(request: Request) -> AppointmentsLookup:
    return request.app.state.lookup


def _read(kind: str, patient_id: str, rows: list[dict]) -> list[dict]:
    audit("records.read", service="records", patient_id=patient_id, kind=kind, count=len(rows))  # ids and counts, never content
    return rows


@router.get("/records")
def summary(patient_id: str = Depends(require_patient), st: Store = Depends(get_store)):
    out = {"labs": st.labs(patient_id), "medications": st.medications(patient_id),
           "allergies": st.allergies(patient_id), "visits": st.visits(patient_id)}
    audit("records.read", service="records", patient_id=patient_id, kind="summary", count=sum(len(v) for v in out.values()))
    return out


@router.get("/records/labs")
def labs(patient_id: str = Depends(require_patient), st: Store = Depends(get_store)):
    return _read("labs", patient_id, st.labs(patient_id))


@router.get("/records/medications")
def medications(patient_id: str = Depends(require_patient), st: Store = Depends(get_store)):
    return _read("medications", patient_id, st.medications(patient_id))


@router.get("/records/allergies")
def allergies(patient_id: str = Depends(require_patient), st: Store = Depends(get_store)):
    return _read("allergies", patient_id, st.allergies(patient_id))


@router.get("/records/visits")
def visits(patient_id: str = Depends(require_patient), st: Store = Depends(get_store)):
    return _read("visits", patient_id, st.visits(patient_id))


# ---------------------------------------------------------------- a doctor, for patients they have an appointment with
class VisitNoteIn(BaseModel):
    summary: str = Field(min_length=3, max_length=400)


def _my_patient(patient_id: str, doctor_id: str, lookup: AppointmentsLookup) -> None:
    """A doctor reaches a patient's records only through an appointment with them. Anything else looks like "not found"."""
    try:
        ok = lookup.has_relationship(doctor_id, patient_id)
    except LookupUnavailable:
        raise HTTPException(503, "The scheduling system is unavailable right now. Please try again in a moment.") from None
    if not ok:
        audit("records.doctor_denied", service="records", doctor_id=doctor_id, patient_id=patient_id)
        raise HTTPException(403, "You have no appointment with this patient.")


@router.get("/doctor/patients/{patient_id}/records", dependencies=[Depends(require_staff_role("doctor"))])
def doctor_view_records(patient_id: str, doctor_id: str = Depends(require_doctor), st: Store = Depends(get_store),
                        lookup: AppointmentsLookup = Depends(get_lookup)):
    _my_patient(patient_id, doctor_id, lookup)
    out = {"labs": st.labs(patient_id), "medications": st.medications(patient_id),
           "allergies": st.allergies(patient_id), "visits": st.visits(patient_id)}
    audit("records.doctor_read", service="records", doctor_id=doctor_id, patient_id=patient_id)
    return out


@router.post("/doctor/patients/{patient_id}/visits", status_code=201, dependencies=[Depends(require_staff_role("doctor"))])
def doctor_add_visit(patient_id: str, body: VisitNoteIn, doctor_id: str = Depends(require_doctor),
                     st: Store = Depends(get_store), lookup: AppointmentsLookup = Depends(get_lookup)):
    """The doctor's name and speciality come from the appointments service, never from the request."""
    _my_patient(patient_id, doctor_id, lookup)
    try:
        who = lookup.doctor(doctor_id)
    except LookupUnavailable:
        raise HTTPException(503, "The scheduling system is unavailable right now. Please try again in a moment.") from None
    if who is None:
        raise HTTPException(403, "This account is not linked to a doctor.")
    visit = st.add_visit(patient_id, who["name"], who["specialty"], body.summary.strip())
    audit("records.visit_added", service="records", doctor_id=doctor_id, patient_id=patient_id, visit_id=visit["id"])
    return visit
