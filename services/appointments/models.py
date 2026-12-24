"""Database schema (SQLAlchemy 2.0). Works on PostgreSQL and SQLite.

Invariants enforced BY THE DATABASE (not only by application code), so they hold under concurrency:
- a slot has at most one patient (`booked_by`), claimed with a conditional UPDATE in store.py;
- a patient cannot hold two slots that start at the same time (partial unique index below).
"""
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class SpecialtyRow(Base):
    __tablename__ = "specialties"

    key: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    icon: Mapped[str] = mapped_column(String(16))
    description: Mapped[str] = mapped_column(String(400))


class DoctorRow(Base):
    __tablename__ = "doctors"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    specialty_key: Mapped[str] = mapped_column(ForeignKey("specialties.key"), index=True)
    qualification: Mapped[str] = mapped_column(String(200))
    experience_years: Mapped[int] = mapped_column(Integer)
    languages: Mapped[list] = mapped_column(JSON)
    location: Mapped[str] = mapped_column(String(120))
    bio: Mapped[str] = mapped_column(String(600))


class SlotRow(Base):
    __tablename__ = "slots"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    specialty_key: Mapped[str] = mapped_column(ForeignKey("specialties.key"))
    doctor_id: Mapped[str] = mapped_column(ForeignKey("doctors.id"), index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime)  # clinic local time (timezone handling is future work)
    booked_by: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)

    __table_args__ = (
        # One patient, one appointment per start time. Partial index: unbooked slots (NULL) are unconstrained.
        Index("uq_patient_start", "booked_by", "starts_at", unique=True,
              postgresql_where=text("booked_by IS NOT NULL"), sqlite_where=text("booked_by IS NOT NULL")),
        Index("ix_slots_browse", "specialty_key", "starts_at"),
        # A doctor has one slot per start time (doctors add their own slots, so this must hold in the database).
        Index("uq_doctor_start", "doctor_id", "starts_at", unique=True),
    )
