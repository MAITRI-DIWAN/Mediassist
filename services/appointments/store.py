"""Persistence for the appointments service (SQLAlchemy: PostgreSQL in production, SQLite for dev/tests).

The rest of the service only talks to this class. Reads return plain dicts. Writes (`book`, `release`, `swap`) are
ATOMIC: each is one transaction built on conditional UPDATEs, so two concurrent requests can never both win a slot.
"""
import json
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterator, Literal

import uuid

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from common.config import AUTO_CREATE_TABLES, IS_DEV
from common.db import IN_MEMORY_URLS, make_engine
from services.appointments.models import Base, DoctorRow, SlotRow, SpecialtyRow

SEED_FILE = Path(__file__).parent / "seed.json"
TIME_FMT = "%Y-%m-%d %H:%M"

BookResult = Literal["booked", "taken", "clash"]


class _Abort(Exception):
    """Internal: unwind a transaction (rollback) with a result code."""

    def __init__(self, result: str):
        self.result = result


class Store:
    def __init__(self, database_url: str = "sqlite://", *, seed: bool = True):
        """Default is a fresh in-memory SQLite database (tests). Services pass the configured URL explicitly."""
        self.engine = make_engine(database_url)
        if AUTO_CREATE_TABLES or database_url in IN_MEMORY_URLS:
            Base.metadata.create_all(self.engine)
            for ix in SlotRow.__table__.indexes:   # create_all skips indexes added to a table that already exists (older dev databases)
                ix.create(self.engine, checkfirst=True)
        self._sessions = sessionmaker(self.engine, expire_on_commit=False)
        if seed:
            self.seed_if_empty()

    # ------------------------------------------------------------------ plumbing
    @contextmanager
    def session(self) -> Iterator[Session]:
        with self._sessions() as s:
            yield s

    def dispose(self) -> None:
        self.engine.dispose()

    def seed_if_empty(self) -> bool:
        """Load seed.json into an EMPTY database. Safe to call on every start: existing data is never touched."""
        with self._sessions.begin() as s:
            if s.scalar(select(func.count()).select_from(SpecialtyRow)):
                return False
            data = json.loads(SEED_FILE.read_text(encoding="utf-8"))
            s.add_all(SpecialtyRow(**r) for r in data["specialties"])
            s.flush()  # parents before children (foreign keys)
            s.add_all(DoctorRow(id=d["id"], name=d["name"], specialty_key=d["specialty"],
                                qualification=d["qualification"], experience_years=d["experience_years"],
                                languages=d["languages"], location=d["location"], bio=d["bio"])
                      for d in data["doctors"])
            s.flush()
            s.add_all(SlotRow(id=x["id"], specialty_key=x["specialty"], doctor_id=x["doctor_id"],
                              starts_at=datetime.strptime(x["start"], TIME_FMT), booked_by=x["booked_by"] if IS_DEV else None)  # no made-up bookings in production
                      for x in data["slots"])
        return True

    # ------------------------------------------------------------------ views
    @staticmethod
    def _slot_view(slot: SlotRow, doctor_name: str) -> dict:
        return {"id": slot.id, "specialty": slot.specialty_key, "doctor_id": slot.doctor_id, "doctor": doctor_name,
                "start": slot.starts_at.strftime(TIME_FMT), "booked_by": slot.booked_by}

    @staticmethod
    def _doctor_view(d: DoctorRow) -> dict:
        return {"id": d.id, "name": d.name, "specialty": d.specialty_key, "qualification": d.qualification,
                "experience_years": d.experience_years, "languages": list(d.languages), "location": d.location,
                "bio": d.bio}

    def _slots_query(self):
        return select(SlotRow, DoctorRow.name).join(DoctorRow, DoctorRow.id == SlotRow.doctor_id)

    # ------------------------------------------------------------------ directory reads
    def specialties(self) -> list[dict]:
        with self.session() as s:
            return [{"key": r.key, "name": r.name, "icon": r.icon, "description": r.description}
                    for r in s.scalars(select(SpecialtyRow).order_by(SpecialtyRow.key))]

    def doctors(self) -> list[dict]:
        with self.session() as s:
            return [self._doctor_view(d) for d in s.scalars(select(DoctorRow).order_by(DoctorRow.id))]

    def get_doctor(self, doctor_id: str) -> dict | None:
        with self.session() as s:
            d = s.get(DoctorRow, doctor_id)
            return self._doctor_view(d) if d else None

    # ------------------------------------------------------------------ slot reads
    def get_slot(self, slot_id: str) -> dict | None:
        with self.session() as s:
            row = s.execute(self._slots_query().where(SlotRow.id == slot_id)).first()
            return self._slot_view(*row) if row else None

    def slots(self) -> list[dict]:
        with self.session() as s:
            return [self._slot_view(*r) for r in s.execute(self._slots_query().order_by(SlotRow.starts_at, SlotRow.id))]

    def list_open_slots(self, *, specialty: str | None = None, date: str | None = None,
                        doctor_id: str | None = None) -> list[dict]:
        """Open slots, earliest first. `date` is YYYY-MM-DD (one day) or YYYY-MM (a month); anything else matches nothing."""
        q = self._slots_query().where(SlotRow.booked_by.is_(None))
        if specialty:
            q = q.where(SlotRow.specialty_key == specialty.lower())
        if doctor_id:
            q = q.where(SlotRow.doctor_id == doctor_id)
        if date:
            window = _date_window(date)
            if window is None:
                return []
            q = q.where(SlotRow.starts_at >= window[0], SlotRow.starts_at < window[1])
        with self.session() as s:
            return [self._slot_view(*r) for r in s.execute(q.order_by(SlotRow.starts_at, SlotRow.id))]

    def list_schedule(self, *, doctor_id: str | None = None, date: str | None = None, booked_only: bool = False) -> list[dict]:
        """Open AND booked slots (staff and doctor screens), earliest first."""
        q = self._slots_query()
        if doctor_id:
            q = q.where(SlotRow.doctor_id == doctor_id)
        if booked_only:
            q = q.where(SlotRow.booked_by.is_not(None))
        if date:
            window = _date_window(date)
            if window is None:
                return []
            q = q.where(SlotRow.starts_at >= window[0], SlotRow.starts_at < window[1])
        with self.session() as s:
            return [self._slot_view(*r) for r in s.execute(q.order_by(SlotRow.starts_at, SlotRow.id))]

    def booked_by(self, patient_id: str) -> list[dict]:
        with self.session() as s:
            q = self._slots_query().where(SlotRow.booked_by == patient_id).order_by(SlotRow.starts_at, SlotRow.id)
            return [self._slot_view(*r) for r in s.execute(q)]

    def has_booking_at(self, patient_id: str, start: str, ignore_id: str | None = None) -> bool:
        at = datetime.strptime(start, TIME_FMT)
        with self.session() as s:
            q = select(func.count()).select_from(SlotRow).where(SlotRow.booked_by == patient_id, SlotRow.starts_at == at)
            if ignore_id:
                q = q.where(SlotRow.id != ignore_id)
            return bool(s.scalar(q))

    def has_relationship(self, doctor_id: str, patient_id: str) -> bool:
        """Does this patient hold (or have held) a booking with this doctor? Gates a doctor's access to that patient's records."""
        with self.session() as s:
            return bool(s.scalar(select(func.count()).select_from(SlotRow)
                                 .where(SlotRow.doctor_id == doctor_id, SlotRow.booked_by == patient_id)))

    # ------------------------------------------------------------------ a doctor's own availability
    def add_slot(self, doctor_id: str, start: datetime) -> dict | None:
        """Open a new slot for `doctor_id`. None when the doctor already has a slot at that time (database unique index)."""
        with self.session() as s:
            doc = s.get(DoctorRow, doctor_id)
        if doc is None:
            return None
        with self.session() as s:   # friendly pre-check; the unique index is the real guarantee when two requests race
            if s.scalar(select(func.count()).select_from(SlotRow).where(SlotRow.doctor_id == doctor_id, SlotRow.starts_at == start)):
                return None
        row = SlotRow(id=f"slot-{uuid.uuid4().hex[:8]}", specialty_key=doc.specialty_key, doctor_id=doctor_id, starts_at=start, booked_by=None)
        try:
            with self._sessions.begin() as s:
                s.add(row)
        except IntegrityError:
            return None
        return self._slot_view(row, doc.name)

    def remove_open_slot(self, doctor_id: str, slot_id: str) -> Literal["ok", "missing", "booked"]:
        """Delete one of the doctor's OWN slots, only while nobody has booked it (one conditional DELETE)."""
        with self._sessions.begin() as s:
            row = s.get(SlotRow, slot_id)
            if row is None or row.doctor_id != doctor_id:
                return "missing"
            n = s.execute(delete(SlotRow).where(SlotRow.id == slot_id, SlotRow.doctor_id == doctor_id,
                                                SlotRow.booked_by.is_(None))).rowcount
        return "ok" if n == 1 else "booked"

    def clear_leave(self, doctor_id: str, first_day: datetime, last_day: datetime) -> tuple[int, list[dict]]:
        """Time off: delete the doctor's OPEN slots from `first_day` through the end of `last_day`. Booked slots are not
        touched (a patient holds them): they are returned so the doctor and front desk can move those patients."""
        end = last_day + timedelta(days=1)
        with self._sessions.begin() as s:
            removed = s.execute(delete(SlotRow).where(SlotRow.doctor_id == doctor_id, SlotRow.booked_by.is_(None),
                                                      SlotRow.starts_at >= first_day, SlotRow.starts_at < end)).rowcount
            doc = s.get(DoctorRow, doctor_id)
            kept = s.scalars(select(SlotRow).where(SlotRow.doctor_id == doctor_id, SlotRow.booked_by.is_not(None),
                                                   SlotRow.starts_at >= first_day, SlotRow.starts_at < end)
                             .order_by(SlotRow.starts_at)).all()
        return removed, [self._slot_view(r, doc.name if doc else "") for r in kept]

    # ------------------------------------------------------------------ atomic writes
    def book(self, slot_id: str, patient_id: str) -> BookResult:
        """Claim a free slot. One conditional UPDATE: exactly one concurrent caller can succeed."""
        try:
            with self._sessions.begin() as s:
                n = s.execute(update(SlotRow).where(SlotRow.id == slot_id, SlotRow.booked_by.is_(None))
                              .values(booked_by=patient_id)).rowcount
                if n != 1:
                    raise _Abort("taken")
            return "booked"
        except IntegrityError:  # unique (patient, start): the patient already holds another slot at this time
            return "clash"
        except _Abort as a:
            return a.result  # type: ignore[return-value]

    def release(self, slot_id: str, patient_id: str) -> bool:
        """Free a slot, only if `patient_id` holds it."""
        with self._sessions.begin() as s:
            n = s.execute(update(SlotRow).where(SlotRow.id == slot_id, SlotRow.booked_by == patient_id)
                          .values(booked_by=None)).rowcount
        return n == 1

    def swap(self, old_slot_id: str, new_slot_id: str, patient_id: str) -> BookResult:
        """Move a booking in ONE transaction: both changes happen or neither (no half-moved appointment)."""
        try:
            with self._sessions.begin() as s:
                freed = s.execute(update(SlotRow).where(SlotRow.id == old_slot_id, SlotRow.booked_by == patient_id)
                                  .values(booked_by=None)).rowcount
                if freed != 1:
                    raise _Abort("taken")
                claimed = s.execute(update(SlotRow).where(SlotRow.id == new_slot_id, SlotRow.booked_by.is_(None))
                                    .values(booked_by=patient_id)).rowcount
                if claimed != 1:
                    raise _Abort("taken")  # rollback restores the old booking
            return "booked"
        except IntegrityError:
            return "clash"
        except _Abort as a:
            return a.result  # type: ignore[return-value]


def _date_window(date: str) -> tuple[datetime, datetime] | None:
    try:
        if len(date) == 10:
            start = datetime.strptime(date, "%Y-%m-%d")
            return start, start + timedelta(days=1)
        if len(date) == 7:
            start = datetime.strptime(date, "%Y-%m")
            nxt = start.replace(year=start.year + (start.month == 12), month=start.month % 12 + 1)
            return start, nxt
    except ValueError:
        pass
    return None
