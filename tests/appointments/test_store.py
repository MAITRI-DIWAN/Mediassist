"""The database layer: persistence, atomicity under concurrency, DB-enforced invariants.

Runs on SQLite by default. Set TEST_DATABASE_URL to a SCRATCH PostgreSQL database to run the same tests on PostgreSQL
(the tables of that database are dropped and recreated; never point it at real data).
"""
import os
import threading
from datetime import datetime

import pytest
from sqlalchemy import select

from services.appointments.models import Base, SlotRow
from services.appointments.store import Store

P1, P2, P3 = "patient-001", "patient-002", "patient-003"
PG_URL = os.getenv("TEST_DATABASE_URL")


@pytest.fixture(params=["sqlite"] + (["postgres"] if PG_URL else []))
def db_url(request, tmp_path):
    if request.param == "postgres":
        s = Store(PG_URL, seed=False)
        Base.metadata.drop_all(s.engine)
        s.dispose()
        return PG_URL
    return f"sqlite:///{(tmp_path / 'test.db').as_posix()}"   # a FILE: real connections, real concurrency


def count(store, model):
    with store.session() as s:
        return len(s.scalars(select(model)).all())


# ---------------------------------------------------------------- seeding & persistence
def test_seed_loads_once_and_never_overwrites_existing_data(db_url):
    s1 = Store(db_url)
    assert (len(s1.specialties()), len(s1.doctors()), len(s1.slots())) == (6, 8, 21)
    assert s1.book("slot-101", P3) == "booked"
    s1.dispose()
    s2 = Store(db_url)                                         # "restart": seed must not run again or reset bookings
    assert len(s2.slots()) == 21 and s2.get_slot("slot-101")["booked_by"] == P3
    assert s2.seed_if_empty() is False
    s2.dispose()


def test_bookings_survive_a_restart(db_url):
    s1 = Store(db_url)
    s1.book("slot-301", P3)
    s1.dispose()
    s2 = Store(db_url)
    assert [a["id"] for a in s2.booked_by(P3)] == ["slot-301"]
    assert "slot-301" not in {x["id"] for x in s2.list_open_slots()}


def test_views_have_the_shape_the_api_expects(db_url):
    s = Store(db_url)
    slot = s.get_slot("slot-101")
    assert slot == {"id": "slot-101", "specialty": "general", "doctor_id": "doc-01", "doctor": "Dr. Meera Iyer",
                    "start": "2027-01-12 09:00", "booked_by": None}
    doc = s.get_doctor("doc-01")
    assert doc["languages"] == ["English", "Hindi", "Tamil"] and doc["specialty"] == "general"
    assert s.get_slot("nope") is None and s.get_doctor("nope") is None


# ---------------------------------------------------------------- queries
def test_open_slot_filters_ordering_and_date_windows(db_url):
    s = Store(db_url)
    day = s.list_open_slots(date="2027-01-12")
    assert {"slot-101", "slot-102"} <= {x["id"] for x in day} and all(x["start"].startswith("2027-01-12") for x in day)
    month = s.list_open_slots(date="2027-01")
    assert len(month) == len(s.list_open_slots()) > len(day)
    assert s.list_open_slots(date="2026-12") == [] and s.list_open_slots(date="garbage") == []
    assert [x["id"] for x in s.list_open_slots(doctor_id="doc-04")] == ["slot-301", "slot-302", "slot-303"]
    assert all(x["specialty"] == "cardiology" for x in s.list_open_slots(specialty="CARDIOLOGY"))
    starts = [x["start"] for x in s.list_open_slots()]
    assert starts == sorted(starts)


def test_december_month_window_rolls_into_next_year(db_url):
    s = Store(db_url)
    with s.session() as db:
        db.get(SlotRow, "slot-101").starts_at = datetime(2026, 12, 31, 23, 30)
        db.commit()
    assert [x["id"] for x in s.list_open_slots(date="2026-12")] == ["slot-101"]
    assert [x["id"] for x in s.list_open_slots(date="2026-12-31")] == ["slot-101"]


# ---------------------------------------------------------------- atomic writes
def test_book_is_first_come_first_served(db_url):
    s = Store(db_url)
    assert s.book("slot-101", P1) == "booked"
    assert s.book("slot-101", P2) == "taken"
    assert s.get_slot("slot-101")["booked_by"] == P1
    assert s.book("ghost", P1) == "taken"


def test_database_blocks_two_appointments_at_the_same_time_for_one_patient(db_url):
    s = Store(db_url)
    with s.session() as db:
        db.get(SlotRow, "slot-201").starts_at = datetime(2027, 1, 14, 10, 30)   # same start as P1's slot-202
        db.get(SlotRow, "slot-201").doctor_id = "doc-08"                        # (a doctor has one slot per start time)
        db.commit()
    assert s.book("slot-201", P1) == "clash"                  # enforced by the unique index, even bypassing domain checks
    assert s.get_slot("slot-201")["booked_by"] is None        # and nothing half-applied
    assert s.book("slot-201", P2) == "booked"                 # a different patient is fine


def test_release_only_by_the_holder(db_url):
    s = Store(db_url)
    assert s.release("slot-202", P2) is False and s.get_slot("slot-202")["booked_by"] == P1
    assert s.release("slot-202", P1) is True and s.get_slot("slot-202")["booked_by"] is None
    assert s.release("slot-202", P1) is False


def test_swap_moves_the_booking_atomically(db_url):
    s = Store(db_url)
    assert s.swap("slot-202", "slot-201", P1) == "booked"
    assert (s.get_slot("slot-202")["booked_by"], s.get_slot("slot-201")["booked_by"]) == (None, P1)


@pytest.mark.parametrize("old,new", [("slot-202", "slot-103"), ("slot-202", "ghost"), ("slot-103", "slot-201")])
def test_failed_swap_rolls_back_completely(db_url, old, new):
    s = Store(db_url)
    before = [(x["id"], x["booked_by"]) for x in s.slots()]
    assert s.swap(old, new, P1) == "taken"
    assert [(x["id"], x["booked_by"]) for x in s.slots()] == before      # the freed slot was restored


def test_concurrent_requests_cannot_double_book_a_slot(db_url):
    """The real reason for a database: 12 patients hit the same slot at once; exactly one wins."""
    s = Store(db_url)
    patients = [f"racer-{i}" for i in range(12)]
    results, barrier = {}, threading.Barrier(len(patients))

    def attempt(pid):
        barrier.wait()                                         # release all threads together
        results[pid] = s.book("slot-101", pid)

    threads = [threading.Thread(target=attempt, args=(p,)) for p in patients]
    [t.start() for t in threads]
    [t.join() for t in threads]
    winners = [p for p, r in results.items() if r == "booked"]
    assert len(winners) == 1 and all(r in ("booked", "taken") for r in results.values())
    assert s.get_slot("slot-101")["booked_by"] == winners[0]
    with s.session() as db:                                    # and the table agrees: one holder, no duplicates
        holders = db.scalars(select(SlotRow.booked_by).where(SlotRow.id == "slot-101")).all()
    assert holders == winners
