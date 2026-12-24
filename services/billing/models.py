"""Billing database (SQLAlchemy 2.0). Money is whole cents (integers), never floats.

Invariant enforced BY THE DATABASE: an invoice can never be overpaid (CHECK) and a payment is one conditional UPDATE.
"""
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class InvoiceRow(Base):
    __tablename__ = "invoices"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(String(200))
    amount_cents: Mapped[int] = mapped_column(Integer)
    paid_cents: Mapped[int] = mapped_column(Integer, default=0)
    issued_on: Mapped[date] = mapped_column(Date)
    due_on: Mapped[date] = mapped_column(Date)

    __table_args__ = (
        CheckConstraint("amount_cents > 0", name="ck_invoice_amount_positive"),
        CheckConstraint("paid_cents >= 0 AND paid_cents <= amount_cents", name="ck_invoice_not_overpaid"),
        Index("ix_invoices_patient", "patient_id", "issued_on"),
    )


class PaymentRow(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    invoice_id: Mapped[str] = mapped_column(ForeignKey("invoices.id"), index=True)
    amount_cents: Mapped[int] = mapped_column(Integer)
    method: Mapped[str] = mapped_column(String(24))   # "cash" | "card" | "bank" | "insurance": a label only, never card data
    recorded_by: Mapped[str] = mapped_column(String(64))
    recorded_at: Mapped[datetime] = mapped_column(DateTime)

    __table_args__ = (CheckConstraint("amount_cents > 0", name="ck_payment_amount_positive"),)


class InsuranceRow(Base):
    __tablename__ = "insurance_policies"

    patient_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    provider: Mapped[str] = mapped_column(String(120))
    plan: Mapped[str] = mapped_column(String(120))
    member_id_last4: Mapped[str] = mapped_column(String(4))   # only the last four characters are ever stored
    coverage_percent: Mapped[int] = mapped_column(Integer)
    covers: Mapped[str] = mapped_column(String(300))
    excludes: Mapped[str] = mapped_column(String(300))
    valid_until: Mapped[date] = mapped_column(Date)

    __table_args__ = (CheckConstraint("coverage_percent >= 0 AND coverage_percent <= 100", name="ck_coverage_range"),)
