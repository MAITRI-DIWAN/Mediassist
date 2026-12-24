"""Identity propagation and internal-call authentication shared by all services.

Trust model: only the gateway authenticates users. It sets PATIENT_HEADER; internal services trust that header
only when the request also carries the INTERNAL_TOKEN. Clients can never set either header themselves because the
gateway strips and overwrites them.
"""
import hmac
import uuid

from fastapi import Header, HTTPException

from common.config import INTERNAL_TOKEN

PATIENT_HEADER = "X-Patient-Id"          # set by the gateway after authentication
INTERNAL_HEADER = "X-Internal-Token"     # proves the caller is another MediAssist service
REQUEST_ID_HEADER = "X-Request-ID"       # correlation id across services
USER_ID_HEADER = "X-User-Id"             # set by the gateway: the signed-in account
USER_ROLE_HEADER = "X-User-Role"         # set by the gateway: patient | doctor | staff | admin
DOCTOR_HEADER = "X-Doctor-Id"            # set by the gateway for doctor accounts: the doctor record they are linked to


def internal_headers(patient_id: str | None = None, request_id: str | None = None,
                     user_id: str | None = None, role: str | None = None,
                     doctor_id: str | None = None) -> dict[str, str]:
    h = {INTERNAL_HEADER: INTERNAL_TOKEN, REQUEST_ID_HEADER: request_id or uuid.uuid4().hex}
    if patient_id:
        h[PATIENT_HEADER] = patient_id
    if user_id:
        h[USER_ID_HEADER] = user_id
    if role:
        h[USER_ROLE_HEADER] = role
    if doctor_id:
        h[DOCTOR_HEADER] = doctor_id
    return h


def require_internal(x_internal_token: str | None = Header(default=None, alias=INTERNAL_HEADER)) -> None:
    """FastAPI dependency: reject callers that do not present the internal token."""
    if not x_internal_token or not hmac.compare_digest(x_internal_token, INTERNAL_TOKEN):
        raise HTTPException(401, "Internal service credentials required.")


def require_staff_role(*roles: str):
    """FastAPI dependency factory: the gateway-forwarded role must be one of `roles` (always combined with require_internal)."""
    def dependency(x_user_role: str | None = Header(default=None, alias=USER_ROLE_HEADER)) -> str:
        if x_user_role not in roles:
            raise HTTPException(403, "You do not have access to this.")
        return x_user_role
    return dependency


def require_doctor(x_doctor_id: str | None = Header(default=None, alias=DOCTOR_HEADER)) -> str:
    if not x_doctor_id:
        raise HTTPException(403, "This account is not linked to a doctor.")
    return x_doctor_id


def require_patient(x_patient_id: str | None = Header(default=None, alias=PATIENT_HEADER)) -> str:
    """FastAPI dependency: the authenticated patient id forwarded by the gateway."""
    if not x_patient_id:
        raise HTTPException(401, "Patient identity required.")
    return x_patient_id
