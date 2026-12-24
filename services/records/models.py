"""Records database (SQLAlchemy 2.0). Every row belongs to exactly one patient (`patient_id`); every read filters on it."""
from datetime import date

from sqlalchemy import Boolean, Date, Index, Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class LabResultRow(Base):
    __tablename__ = "lab_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(String(64))
    test: Mapped[str] = mapped_column(String(120))
    value: Mapped[str] = mapped_column(String(40))
    unit: Mapped[str] = mapped_column(String(24))
    reference_range: Mapped[str] = mapped_column(String(60))
    flag: Mapped[str] = mapped_column(String(12))  # "normal" | "high" | "low", as set by the lab
    taken_on: Mapped[date] = mapped_column(Date)

    __table_args__ = (Index("ix_labs_patient_date", "patient_id", "taken_on"),)


class MedicationRow(Base):
    __tablename__ = "medications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(120))
    dose: Mapped[str] = mapped_column(String(60))        # as prescribed by the clinician; shown, never advised on
    schedule: Mapped[str] = mapped_column(String(80))
    prescribed_by: Mapped[str] = mapped_column(String(120))
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class AllergyRow(Base):
    __tablename__ = "allergies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(String(64), index=True)
    substance: Mapped[str] = mapped_column(String(120))
    reaction: Mapped[str] = mapped_column(String(160))
    severity: Mapped[str] = mapped_column(String(16))


class VisitRow(Base):
    __tablename__ = "visits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(String(64))
    visited_on: Mapped[date] = mapped_column(Date)
    doctor: Mapped[str] = mapped_column(String(120))
    specialty: Mapped[str] = mapped_column(String(80))
    summary: Mapped[str] = mapped_column(String(400))

    __table_args__ = (Index("ix_visits_patient_date", "patient_id", "visited_on"),)
