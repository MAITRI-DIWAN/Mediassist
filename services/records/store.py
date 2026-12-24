"""Persistence for the records service. Every read takes a patient id and filters on it: there is no "list everyone" method."""
import json
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Iterator

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from common.config import AUTO_CREATE_TABLES, IS_DEV
from common.db import IN_MEMORY_URLS, make_engine
from services.records.models import AllergyRow, Base, LabResultRow, MedicationRow, VisitRow

SEED_FILE = Path(__file__).parent / "seed.json"


def _iso(d: date) -> str:
    return d.isoformat()


class Store:
    def __init__(self, database_url: str = "sqlite://", *, seed: bool = True):
        self.engine = make_engine(database_url)
        if AUTO_CREATE_TABLES or database_url in IN_MEMORY_URLS:
            Base.metadata.create_all(self.engine)
        self._sessions = sessionmaker(self.engine, expire_on_commit=False)
        if seed and IS_DEV:  # synthetic demo records exist only in dev; production starts empty
            self.seed_if_empty()

    @contextmanager
    def session(self) -> Iterator[Session]:
        with self._sessions() as s:
            yield s

    def dispose(self) -> None:
        self.engine.dispose()

    def seed_if_empty(self) -> bool:
        with self._sessions.begin() as s:
            if s.scalar(select(func.count()).select_from(VisitRow)):
                return False
            d = json.loads(SEED_FILE.read_text(encoding="utf-8"))
            s.add_all(LabResultRow(**{**r, "taken_on": date.fromisoformat(r["taken_on"])}) for r in d["labs"])
            s.add_all(MedicationRow(**r) for r in d["medications"])
            s.add_all(AllergyRow(**r) for r in d["allergies"])
            s.add_all(VisitRow(**{**r, "visited_on": date.fromisoformat(r["visited_on"])}) for r in d["visits"])
        return True

    # ------------------------------------------------------------------ doctor write
    def add_visit(self, patient_id: str, doctor: str, specialty: str, summary: str, on: date | None = None) -> dict:
        row = VisitRow(patient_id=patient_id, visited_on=on or date.today(), doctor=doctor[:120], specialty=specialty[:80],
                       summary=summary[:400])
        with self._sessions.begin() as s:
            s.add(row)
        return {"id": row.id, "date": _iso(row.visited_on), "doctor": row.doctor, "specialty": row.specialty, "summary": row.summary}

    # ------------------------------------------------------------------ reads (always for ONE patient)
    def labs(self, patient_id: str) -> list[dict]:
        with self.session() as s:
            rows = s.scalars(select(LabResultRow).where(LabResultRow.patient_id == patient_id)
                             .order_by(LabResultRow.taken_on.desc(), LabResultRow.id)).all()
        return [{"id": r.id, "test": r.test, "value": r.value, "unit": r.unit, "reference_range": r.reference_range,
                 "flag": r.flag, "date": _iso(r.taken_on)} for r in rows]

    def medications(self, patient_id: str) -> list[dict]:
        with self.session() as s:
            rows = s.scalars(select(MedicationRow).where(MedicationRow.patient_id == patient_id)
                             .order_by(MedicationRow.active.desc(), MedicationRow.name)).all()
        return [{"id": r.id, "name": r.name, "dose": r.dose, "schedule": r.schedule,
                 "prescribed_by": r.prescribed_by, "active": r.active} for r in rows]

    def allergies(self, patient_id: str) -> list[dict]:
        with self.session() as s:
            rows = s.scalars(select(AllergyRow).where(AllergyRow.patient_id == patient_id).order_by(AllergyRow.substance)).all()
        return [{"id": r.id, "substance": r.substance, "reaction": r.reaction, "severity": r.severity} for r in rows]

    def visits(self, patient_id: str) -> list[dict]:
        with self.session() as s:
            rows = s.scalars(select(VisitRow).where(VisitRow.patient_id == patient_id)
                             .order_by(VisitRow.visited_on.desc(), VisitRow.id)).all()
        return [{"id": r.id, "date": _iso(r.visited_on), "doctor": r.doctor, "specialty": r.specialty,
                 "summary": r.summary} for r in rows]
