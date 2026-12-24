"""Persistence for the billing service. Reads take a patient id; the only writes are staff actions, and recording a payment
is ONE conditional UPDATE (it cannot overpay an invoice, even when two clerks click at the same time)."""
import json
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterator

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, sessionmaker

from common.config import AUTO_CREATE_TABLES, IS_DEV
from common.db import IN_MEMORY_URLS, make_engine
from services.billing.models import Base, InsuranceRow, InvoiceRow, PaymentRow

SEED_FILE = Path(__file__).parent / "seed.json"
PAYMENT_METHODS = ("cash", "card", "bank", "insurance")


def status_of(amount: int, paid: int, due: date, today: date | None = None) -> str:
    if paid >= amount:
        return "paid"
    if (today or date.today()) > due:
        return "overdue"
    return "partly_paid" if paid else "unpaid"


class Store:
    def __init__(self, database_url: str = "sqlite://", *, seed: bool = True):
        self.engine = make_engine(database_url)
        if AUTO_CREATE_TABLES or database_url in IN_MEMORY_URLS:
            Base.metadata.create_all(self.engine)
        self._sessions = sessionmaker(self.engine, expire_on_commit=False)
        if seed and IS_DEV:
            self.seed_if_empty()

    @contextmanager
    def session(self) -> Iterator[Session]:
        with self._sessions() as s:
            yield s

    def dispose(self) -> None:
        self.engine.dispose()

    def seed_if_empty(self) -> bool:
        with self._sessions.begin() as s:
            if s.scalar(select(func.count()).select_from(InvoiceRow)):
                return False
            d = json.loads(SEED_FILE.read_text(encoding="utf-8"))
            s.add_all(InvoiceRow(**{**r, "issued_on": date.fromisoformat(r["issued_on"]), "due_on": date.fromisoformat(r["due_on"])})
                      for r in d["invoices"])
            s.add_all(InsuranceRow(**{**r, "valid_until": date.fromisoformat(r["valid_until"])}) for r in d["insurance"])
        return True

    # ------------------------------------------------------------------ views
    @staticmethod
    def _invoice_view(r: InvoiceRow) -> dict:
        return {"id": r.id, "patient_id": r.patient_id, "description": r.description, "amount_cents": r.amount_cents,
                "paid_cents": r.paid_cents, "balance_cents": r.amount_cents - r.paid_cents,
                "issued_on": r.issued_on.isoformat(), "due_on": r.due_on.isoformat(),
                "status": status_of(r.amount_cents, r.paid_cents, r.due_on)}

    # ------------------------------------------------------------------ reads
    def invoices(self, patient_id: str | None = None) -> list[dict]:
        """One patient's invoices. `patient_id=None` is the staff view (everyone), used only by staff endpoints."""
        q = select(InvoiceRow).order_by(InvoiceRow.issued_on.desc(), InvoiceRow.id)
        if patient_id is not None:
            q = q.where(InvoiceRow.patient_id == patient_id)
        with self.session() as s:
            return [self._invoice_view(r) for r in s.scalars(q)]

    def invoice(self, invoice_id: str, patient_id: str | None = None) -> dict | None:
        with self.session() as s:
            r = s.get(InvoiceRow, invoice_id)
            if r is None or (patient_id is not None and r.patient_id != patient_id):
                return None  # someone else's invoice looks exactly like a missing one
            pays = s.scalars(select(PaymentRow).where(PaymentRow.invoice_id == invoice_id).order_by(PaymentRow.id)).all()
        return {**self._invoice_view(r), "payments": [{"amount_cents": p.amount_cents, "method": p.method,
                                                        "date": p.recorded_at.date().isoformat()} for p in pays]}

    def insurance(self, patient_id: str) -> dict | None:
        with self.session() as s:
            r = s.get(InsuranceRow, patient_id)
        if r is None:
            return None
        return {"provider": r.provider, "plan": r.plan, "member_id_last4": r.member_id_last4,
                "coverage_percent": r.coverage_percent, "covers": r.covers, "excludes": r.excludes,
                "valid_until": r.valid_until.isoformat(), "active": r.valid_until >= date.today()}

    # ------------------------------------------------------------------ staff writes
    def create_invoice(self, patient_id: str, description: str, amount_cents: int, due_in_days: int = 30) -> dict:
        today = date.today()
        row = InvoiceRow(id=f"inv-{uuid.uuid4().hex[:8]}", patient_id=patient_id, description=description,
                         amount_cents=amount_cents, paid_cents=0, issued_on=today, due_on=today + timedelta(days=due_in_days))
        with self._sessions.begin() as s:
            s.add(row)
        return self._invoice_view(row)

    def record_payment(self, invoice_id: str, amount_cents: int, method: str, recorded_by: str) -> str:
        """Returns "ok", "missing" or "too_much". One conditional UPDATE: the invoice can never be overpaid."""
        with self._sessions.begin() as s:
            if s.get(InvoiceRow, invoice_id) is None:
                return "missing"
            res = s.execute(update(InvoiceRow).where(InvoiceRow.id == invoice_id,
                                                     InvoiceRow.paid_cents + amount_cents <= InvoiceRow.amount_cents)
                            .values(paid_cents=InvoiceRow.paid_cents + amount_cents))
            if res.rowcount != 1:
                return "too_much"
            s.add(PaymentRow(invoice_id=invoice_id, amount_cents=amount_cents, method=method,
                             recorded_by=recorded_by, recorded_at=datetime.now()))
        return "ok"
