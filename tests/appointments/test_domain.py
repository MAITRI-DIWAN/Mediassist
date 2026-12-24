"""Appointment business rules (no HTTP)."""
from datetime import datetime

import pytest

from services.appointments import domain
from services.appointments.domain import DomainError
from services.appointments.models import SlotRow
from services.appointments.store import Store

P1, P2, P3 = "patient-001", "patient-002", "patient-003"


def test_list_slots_only_open_and_filtered():
    s = Store()
    ids = {x["id"] for x in domain.list_slots(s, specialty="cardiology")}
    assert "slot-201" in ids and "slot-202" not in ids  # 202 is booked
    assert all(i.startswith("slot-2") for i in ids)


def test_list_slots_date_and_doctor_filters_and_ordering():
    s = Store()
    ids = {x["id"] for x in domain.list_slots(s, date="2027-01-12")}
    assert {"slot-101", "slot-102"} <= ids and "slot-301" not in ids
    assert domain.list_slots(s, specialty="cardiology", date="2027-01-12") == []
    assert [x["id"] for x in domain.list_slots(s, doctor_id="doc-04")] == ["slot-301", "slot-302", "slot-303"]
    starts = [x["start"] for x in domain.list_slots(s)]
    assert starts == sorted(starts)


def test_my_appointments_only_own():
    s = Store()
    assert [a["id"] for a in domain.my_appointments(s, P1)] == ["slot-202"]
    assert domain.my_appointments(s, P3) == []


def test_book_requires_confirmation():
    s = Store()
    r = domain.book_slot(s, P1, "slot-101", confirmed=False)
    assert r["status"] == "needs_confirmation" and s.get_slot("slot-101")["booked_by"] is None
    assert domain.book_slot(s, P1, "slot-101", confirmed=True)["status"] == "booked"
    assert s.get_slot("slot-101")["booked_by"] == P1


@pytest.mark.parametrize("slot_id,status", [("slot-103", 409), ("nope", 404)])
def test_cannot_book_taken_or_missing_slot(slot_id, status):
    with pytest.raises(DomainError) as e:
        domain.book_slot(Store(), P1, slot_id, confirmed=True)
    assert e.value.status == status


def test_double_booking_same_time_blocked():
    s = Store()
    with s.session() as db:                                  # make slot-201 start when patient-001's slot-202 does
        db.get(SlotRow, "slot-201").starts_at = datetime(2027, 1, 14, 10, 30)
        db.get(SlotRow, "slot-201").doctor_id = "doc-08"      # a doctor has one slot per start time
        db.commit()
    with pytest.raises(DomainError, match="already have an appointment"):
        domain.book_slot(s, P1, "slot-201", confirmed=True)


def test_cannot_cancel_other_patients_appointment_and_no_existence_leak():
    s = Store()
    with pytest.raises(DomainError) as other:
        domain.cancel_appointment(s, P1, "slot-103", confirmed=True)   # belongs to patient-002
    with pytest.raises(DomainError) as missing:
        domain.cancel_appointment(s, P1, "ghost", confirmed=True)
    assert s.get_slot("slot-103")["booked_by"] == P2
    assert str(other.value) == str(missing.value) and other.value.status == missing.value.status == 404


def test_cancel_preview_then_confirm():
    s = Store()
    assert domain.cancel_appointment(s, P1, "slot-202", confirmed=False)["status"] == "needs_confirmation"
    assert s.get_slot("slot-202")["booked_by"] == P1
    assert domain.cancel_appointment(s, P1, "slot-202", confirmed=True)["status"] == "cancelled"
    assert s.get_slot("slot-202")["booked_by"] is None


def test_reschedule_swaps_atomically_and_needs_confirmation():
    s = Store()
    assert domain.reschedule_appointment(s, P1, "slot-202", "slot-201", confirmed=False)["status"] == "needs_confirmation"
    assert s.get_slot("slot-202")["booked_by"] == P1                   # untouched by the preview
    r = domain.reschedule_appointment(s, P1, "slot-202", "slot-201", confirmed=True)
    assert r["status"] == "rescheduled" and r["from"]["id"] == "slot-202"
    assert s.get_slot("slot-202")["booked_by"] is None and s.get_slot("slot-201")["booked_by"] == P1


@pytest.mark.parametrize("old,new", [
    ("slot-103", "slot-201"),   # old belongs to another patient
    ("slot-202", "slot-103"),   # new is taken
    ("slot-202", "nope"),       # new missing
    ("slot-202", "slot-202"),   # same slot
])
def test_reschedule_rejects_bad_requests_without_changes(old, new):
    s = Store()
    before = [x["booked_by"] for x in s.slots()]
    with pytest.raises(DomainError):
        domain.reschedule_appointment(s, P1, old, new, confirmed=True)
    assert [x["booked_by"] for x in s.slots()] == before
