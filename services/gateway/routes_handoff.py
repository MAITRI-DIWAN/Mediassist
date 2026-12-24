"""Staff queue of conversations the assistant handed to a person: list, claim, resolve."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from common.audit import audit
from services.gateway.routes_auth import _client_ip, csrf_guard, require_role, store_of

router = APIRouter(dependencies=[Depends(csrf_guard)])
STAFF = Depends(require_role("staff", "admin"))


class ResolveIn(BaseModel):
    outcome: Literal["reached_patient", "no_answer", "advised_emergency_care", "not_needed"]
    note: str | None = Field(default=None, max_length=300)


@router.get("/staff/handoffs")
def list_handoffs(request: Request, status: Literal["active", "resolved", "all"] = "active", _: dict = STAFF):
    return store_of(request).list_handoffs(status)


@router.post("/staff/handoffs/{case_id}/claim")
def claim(case_id: str, request: Request, user: dict = STAFF):
    result = store_of(request).claim_handoff(case_id, user["id"])
    if result == "missing":
        raise HTTPException(404, "Case not found.")
    if result == "taken":
        raise HTTPException(409, "Someone else has already taken this case.")
    audit("handoff.claimed", service="gateway", user_id=user["id"], case_id=case_id, ip=_client_ip(request))
    return {"status": "claimed"}


@router.post("/staff/handoffs/{case_id}/resolve")
def resolve(case_id: str, body: ResolveIn, request: Request, user: dict = STAFF):
    note = (body.note or "").strip() or None
    result = store_of(request).resolve_handoff(case_id, user["id"], user["role"] == "admin", body.outcome, note)
    if result == "missing":
        raise HTTPException(404, "Case not found.")
    if result == "done":
        raise HTTPException(409, "This case is already closed.")
    if result == "not_yours":
        raise HTTPException(409, "Another staff member has taken this case.")
    audit("handoff.resolved", service="gateway", user_id=user["id"], case_id=case_id, outcome=body.outcome, ip=_client_ip(request))
    return {"status": "resolved"}
