"""Appointment business rules. No HTTP, no SQL: only rules, on top of the Store's atomic operations.

`confirmed=False` validates everything and returns a preview without changing data. The pre-checks give friendly
errors; the Store's atomic writes are the real guarantee if two requests race (the loser gets "no longer available").
"""
from common.audit import audit
from services.appointments.store import Store

TAKEN = "That time slot is no longer available."
CLASH = "You already have an appointment at that time."
NOT_YOURS = "I couldn't find that appointment on your account."


class DomainError(Exception):
    """A rule was violated. `status` is the HTTP status the API layer should use."""

    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


def view(s: dict) -> dict:
    return {k: s[k] for k in ("id", "specialty", "doctor_id", "doctor", "start")}


def list_slots(store: Store, *, specialty: str | None = None, date: str | None = None,
               doctor_id: str | None = None) -> list[dict]:
    """Open slots, earliest first, optionally filtered by specialty, date (YYYY-MM-DD or YYYY-MM) and/or doctor."""
    return [view(s) for s in store.list_open_slots(specialty=specialty, date=date, doctor_id=doctor_id)]


def my_appointments(store: Store, patient_id: str) -> list[dict]:
    return [view(s) for s in store.booked_by(patient_id)]


def book_slot(store: Store, patient_id: str, slot_id: str, *, confirmed: bool) -> dict:
    slot = store.get_slot(slot_id)
    if slot is None:
        raise DomainError("That time slot doesn't exist.", 404)
    if slot["booked_by"] is not None:
        raise DomainError(TAKEN)
    if store.has_booking_at(patient_id, slot["start"]):
        raise DomainError(CLASH)
    if not confirmed:
        return {"status": "needs_confirmation", "slot": view(slot)}
    result = store.book(slot_id, patient_id)
    if result != "booked":
        raise DomainError(TAKEN if result == "taken" else CLASH)
    audit("appointment.booked", service="appointments", patient_id=patient_id, slot_id=slot_id)
    return {"status": "booked", "slot": view(store.get_slot(slot_id))}


def cancel_appointment(store: Store, patient_id: str, slot_id: str, *, confirmed: bool) -> dict:
    slot = store.get_slot(slot_id)
    # Same message for "missing" and "someone else's" so existence of others' bookings isn't leaked.
    if slot is None or slot["booked_by"] != patient_id:
        raise DomainError(NOT_YOURS, 404)
    if not confirmed:
        return {"status": "needs_confirmation", "slot": view(slot)}
    if not store.release(slot_id, patient_id):
        raise DomainError(NOT_YOURS, 404)  # lost a race with another cancel
    audit("appointment.cancelled", service="appointments", patient_id=patient_id, slot_id=slot_id)
    return {"status": "cancelled", "slot": view(store.get_slot(slot_id))}


def reschedule_appointment(store: Store, patient_id: str, slot_id: str, new_slot_id: str, *, confirmed: bool) -> dict:
    old = store.get_slot(slot_id)
    if old is None or old["booked_by"] != patient_id:
        raise DomainError(NOT_YOURS, 404)
    new = store.get_slot(new_slot_id)
    if new is None:
        raise DomainError("That time slot doesn't exist.", 404)
    if new["id"] == old["id"]:
        raise DomainError("That is already your appointment time.")
    if new["booked_by"] is not None:
        raise DomainError(TAKEN)
    if store.has_booking_at(patient_id, new["start"], ignore_id=old["id"]):
        raise DomainError(CLASH)
    if not confirmed:
        return {"status": "needs_confirmation", "from": view(old), "slot": view(new)}
    result = store.swap(slot_id, new_slot_id, patient_id)  # one transaction: both changes or neither
    if result != "booked":
        raise DomainError(TAKEN if result == "taken" else CLASH)
    audit("appointment.rescheduled", service="appointments", patient_id=patient_id, old=slot_id, new=new_slot_id)
    return {"status": "rescheduled", "from": view(old), "slot": view(store.get_slot(new_slot_id))}
