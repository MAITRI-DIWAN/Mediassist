"""HTTP API of the appointments service. Thin: validates input, calls domain, maps errors to HTTP."""
from collections import Counter
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from common.audit import audit
from common.http import require_doctor, require_internal, require_patient, require_staff_role
from services.appointments import domain
from services.appointments.store import Store

router = APIRouter(dependencies=[Depends(require_internal)])


def get_store(request: Request) -> Store:
    return request.app.state.store


# ---------------------------------------------------------------- directory (no patient identity needed)
def _doctor_view(st: Store, d: dict) -> dict:
    spec = next((s for s in st.specialties() if s["key"] == d["specialty"]), {"name": d["specialty"]})
    slots = domain.list_slots(st, doctor_id=d["id"])
    return {**d, "specialty_name": spec["name"], "next_available": slots[0] if slots else None,
            "open_slot_count": len(slots)}


@router.get("/specialties")
def specialties(st: Store = Depends(get_store)):
    counts = Counter(d["specialty"] for d in st.doctors())
    return [{**s, "doctor_count": counts.get(s["key"], 0)} for s in st.specialties()]


@router.get("/doctors")
def doctors(specialty: str | None = None, q: str | None = None, st: Store = Depends(get_store)):
    out = [_doctor_view(st, d) for d in st.doctors() if not specialty or d["specialty"] == specialty]
    if q:
        needle = q.lower().strip()
        out = [d for d in out if needle in f"{d['name']} {d['specialty_name']} {d['bio']}".lower()]
    return out


@router.get("/doctors/{doctor_id}")
def doctor(doctor_id: str, st: Store = Depends(get_store)):
    d = st.get_doctor(doctor_id)
    if d is None:
        raise HTTPException(404, "Doctor not found.")
    return {**_doctor_view(st, d), "slots": domain.list_slots(st, doctor_id=doctor_id)}


@router.get("/slots")
def slots(specialty: str | None = None, doctor_id: str | None = None, date: str | None = None,
          st: Store = Depends(get_store)):
    return domain.list_slots(st, specialty=specialty, doctor_id=doctor_id, date=date)


# ---------------------------------------------------------------- staff views (role forwarded by the gateway)
def _schedule_row(s: dict) -> dict:
    return {"id": s["id"], "specialty": s["specialty"], "doctor_id": s["doctor_id"], "doctor": s["doctor"],
            "start": s["start"], "booked": s["booked_by"] is not None, "patient_id": s["booked_by"]}


@router.get("/doctor/schedule", dependencies=[Depends(require_staff_role("doctor"))])
def doctor_schedule(date: str | None = None, doctor_id: str = Depends(require_doctor), st: Store = Depends(get_store)):
    """A doctor's own slots, open and booked. The doctor is the one the gateway says this account is linked to:
    the client cannot ask for someone else's schedule."""
    return [_schedule_row(s) for s in st.list_schedule(doctor_id=doctor_id, date=date)]


@router.get("/staff/appointments", dependencies=[Depends(require_staff_role("staff", "admin"))])
def staff_appointments(date: str | None = None, doctor_id: str | None = None, st: Store = Depends(get_store)):
    """Every booked appointment (front desk), optionally for one day and/or one doctor."""
    return [_schedule_row(s) for s in st.list_schedule(doctor_id=doctor_id, date=date, booked_only=True)]


# ---------------------------------------------------------------- a doctor manages their own availability
TIME_FMT = "%Y-%m-%d %H:%M"
MAX_DAYS_AHEAD, MAX_LEAVE_DAYS = 180, 60
DOCTOR_ONLY = Depends(require_staff_role("doctor"))


class NewSlotIn(BaseModel):
    start: str = Field(description="YYYY-MM-DD HH:MM, clinic local time", max_length=16)


class LeaveIn(BaseModel):
    from_date: str = Field(max_length=10)
    to_date: str = Field(max_length=10)


def _parse(value: str, fmt: str, what: str) -> datetime:
    try:
        return datetime.strptime(value, fmt)
    except ValueError:
        raise HTTPException(422, f"{what} must look like {datetime(2027, 1, 12, 9, 0).strftime(fmt)}.") from None


@router.post("/doctor/slots", status_code=201, dependencies=[DOCTOR_ONLY])
def add_slot(body: NewSlotIn, doctor_id: str = Depends(require_doctor), st: Store = Depends(get_store)):
    start = _parse(body.start, TIME_FMT, "Start time")
    now = datetime.now()
    if start <= now:
        raise HTTPException(422, "A new slot must be in the future.")
    if start > now + timedelta(days=MAX_DAYS_AHEAD):
        raise HTTPException(422, f"Slots can be opened up to {MAX_DAYS_AHEAD} days ahead.")
    if start.minute % 15:
        raise HTTPException(422, "Slots start on the quarter hour (:00, :15, :30, :45).")
    slot = st.add_slot(doctor_id, start)
    if slot is None:
        raise HTTPException(409, "You already have a slot at that time.")
    audit("doctor.slot_added", service="appointments", doctor_id=doctor_id, slot_id=slot["id"])
    return _schedule_row(slot)


@router.delete("/doctor/slots/{slot_id}", dependencies=[DOCTOR_ONLY])
def remove_slot(slot_id: str, doctor_id: str = Depends(require_doctor), st: Store = Depends(get_store)):
    result = st.remove_open_slot(doctor_id, slot_id)
    if result == "missing":
        raise HTTPException(404, "Slot not found.")  # also what someone else's slot looks like
    if result == "booked":
        raise HTTPException(409, "A patient has booked this slot. Ask the front desk to move the appointment first.")
    audit("doctor.slot_removed", service="appointments", doctor_id=doctor_id, slot_id=slot_id)
    return {"status": "removed"}


@router.post("/doctor/leave", dependencies=[DOCTOR_ONLY])
def take_leave(body: LeaveIn, doctor_id: str = Depends(require_doctor), st: Store = Depends(get_store)):
    first, last = _parse(body.from_date, "%Y-%m-%d", "From date"), _parse(body.to_date, "%Y-%m-%d", "To date")
    if last < first:
        raise HTTPException(422, "The end date is before the start date.")
    if (last - first).days >= MAX_LEAVE_DAYS:
        raise HTTPException(422, f"Leave can cover at most {MAX_LEAVE_DAYS} days at a time.")
    if last < datetime.now().replace(hour=0, minute=0, second=0, microsecond=0):
        raise HTTPException(422, "That period is already over.")
    removed, still_booked = st.clear_leave(doctor_id, first, last)
    audit("doctor.leave", service="appointments", doctor_id=doctor_id, removed=removed, still_booked=len(still_booked))
    return {"removed_open_slots": removed, "still_booked": [_schedule_row(s) for s in still_booked]}


@router.get("/internal/relationship")
def relationship(doctor_id: str, patient_id: str, st: Store = Depends(get_store)):
    """Service-to-service (internal token only): has this patient booked with this doctor?"""
    return {"has_relationship": st.has_relationship(doctor_id, patient_id)}


# ---------------------------------------------------------------- bookings (patient identity required)
class BookIn(BaseModel):
    slot_id: str = Field(min_length=1, max_length=64)


class RescheduleIn(BaseModel):
    new_slot_id: str = Field(min_length=1, max_length=64)


def _run(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except domain.DomainError as e:
        raise HTTPException(e.status, str(e)) from None


@router.get("/appointments")
def appointments(patient_id: str = Depends(require_patient), st: Store = Depends(get_store)):
    return domain.my_appointments(st, patient_id)


@router.post("/appointments", status_code=201)
def book(body: BookIn, response: Response, dry_run: bool = False, patient_id: str = Depends(require_patient),
         st: Store = Depends(get_store)):
    """201 + status "booked". With `dry_run=true`: validates only, 200 + status "needs_confirmation"."""
    if dry_run:
        response.status_code = 200
    return _run(domain.book_slot, st, patient_id, body.slot_id, confirmed=not dry_run)


@router.delete("/appointments/{slot_id}")
def cancel(slot_id: str, dry_run: bool = False, patient_id: str = Depends(require_patient),
           st: Store = Depends(get_store)):
    return _run(domain.cancel_appointment, st, patient_id, slot_id, confirmed=not dry_run)


@router.post("/appointments/{slot_id}/reschedule")
def reschedule(slot_id: str, body: RescheduleIn, dry_run: bool = False,
               patient_id: str = Depends(require_patient), st: Store = Depends(get_store)):
    return _run(domain.reschedule_appointment, st, patient_id, slot_id, body.new_slot_id, confirmed=not dry_run)
