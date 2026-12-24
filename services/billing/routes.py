"""HTTP API of the billing service. Patients read their own bills; staff and admins create invoices and record payments.
No card or bank numbers are ever accepted: a payment is an amount and a method label."""
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field

from common.audit import audit
from common.http import USER_ID_HEADER, require_internal, require_patient, require_staff_role
from services.billing.store import Store

router = APIRouter(dependencies=[Depends(require_internal)])


def get_store(request: Request) -> Store:
    return request.app.state.store


# ---------------------------------------------------------------- patient (own data only)
@router.get("/invoices")
def my_invoices(patient_id: str = Depends(require_patient), st: Store = Depends(get_store)):
    rows = st.invoices(patient_id)
    audit("billing.read", service="billing", patient_id=patient_id, kind="invoices", count=len(rows))
    return rows


@router.get("/invoices/{invoice_id}")
def my_invoice(invoice_id: str, patient_id: str = Depends(require_patient), st: Store = Depends(get_store)):
    inv = st.invoice(invoice_id, patient_id)
    if inv is None:
        raise HTTPException(404, "Invoice not found.")
    return inv


@router.get("/insurance")
def my_insurance(patient_id: str = Depends(require_patient), st: Store = Depends(get_store)):
    ins = st.insurance(patient_id)
    audit("billing.read", service="billing", patient_id=patient_id, kind="insurance", count=1 if ins else 0)
    return {"insurance": ins}


@router.get("/billing/summary")
def my_summary(patient_id: str = Depends(require_patient), st: Store = Depends(get_store)):
    rows = st.invoices(patient_id)
    return {"invoices": rows, "insurance": st.insurance(patient_id),
            "balance_cents": sum(r["balance_cents"] for r in rows)}


# ---------------------------------------------------------------- staff and admin
class InvoiceIn(BaseModel):
    patient_id: str = Field(min_length=1, max_length=64)
    description: str = Field(min_length=1, max_length=200)
    amount_cents: int = Field(gt=0, le=100_000_000)
    due_in_days: int = Field(default=30, ge=0, le=365)


class PaymentIn(BaseModel):
    amount_cents: int = Field(gt=0, le=100_000_000)
    method: Literal["cash", "card", "bank", "insurance"]


@router.get("/staff/invoices", dependencies=[Depends(require_staff_role("staff", "admin"))])
def staff_invoices(patient_id: str | None = None, st: Store = Depends(get_store)):
    return st.invoices(patient_id)


@router.post("/staff/invoices", status_code=201, dependencies=[Depends(require_staff_role("staff", "admin"))])
def staff_create_invoice(body: InvoiceIn, user_id: str | None = Header(default=None, alias=USER_ID_HEADER),
                         st: Store = Depends(get_store)):
    inv = st.create_invoice(body.patient_id, body.description, body.amount_cents, body.due_in_days)
    audit("billing.invoice_created", service="billing", invoice_id=inv["id"], by=user_id, amount_cents=inv["amount_cents"])
    return inv


@router.post("/staff/invoices/{invoice_id}/payments", status_code=201,
             dependencies=[Depends(require_staff_role("staff", "admin"))])
def staff_record_payment(invoice_id: str, body: PaymentIn, user_id: str | None = Header(default=None, alias=USER_ID_HEADER),
                         st: Store = Depends(get_store)):
    result = st.record_payment(invoice_id, body.amount_cents, body.method, user_id or "unknown")
    if result == "missing":
        raise HTTPException(404, "Invoice not found.")
    if result == "too_much":
        raise HTTPException(409, "That is more than the balance still owed on this invoice.")
    audit("billing.payment_recorded", service="billing", invoice_id=invoice_id, by=user_id,
          amount_cents=body.amount_cents, method=body.method)
    return st.invoice(invoice_id)
