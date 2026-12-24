"""The gateway's forwarded surface, as data. Adding an endpoint = adding one row (explicit allow-list, no wildcards).
Account endpoints (login, register, admin) are handled by the gateway itself: see routes_auth.py."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Route:
    method: str
    path: str
    target: str                  # "appointments" | "agent" | "records" | "billing"
    auth: bool = False           # True: requires a signed-in user
    roles: tuple[str, ...] = ()  # when auth: roles allowed (empty = any signed-in role)
    names: bool = False          # add `patient_name` to each row of the answer (the gateway owns the names)


PATIENT = ("patient",)

ROUTES: list[Route] = [
    # directory (public)
    Route("GET", "/specialties", "appointments"),
    Route("GET", "/doctors", "appointments"),
    Route("GET", "/doctors/{doctor_id}", "appointments"),
    Route("GET", "/slots", "appointments"),
    # bookings (a signed-in patient's own appointments)
    Route("GET", "/appointments", "appointments", auth=True, roles=PATIENT),
    Route("POST", "/appointments", "appointments", auth=True, roles=PATIENT),
    Route("DELETE", "/appointments/{slot_id}", "appointments", auth=True, roles=PATIENT),
    Route("POST", "/appointments/{slot_id}/reschedule", "appointments", auth=True, roles=PATIENT),
    # staff screens: a doctor's own schedule; the front desk's list of bookings (names added by the gateway)
    Route("GET", "/doctor/schedule", "appointments", auth=True, roles=("doctor",), names=True),
    Route("POST", "/doctor/slots", "appointments", auth=True, roles=("doctor",)),
    Route("DELETE", "/doctor/slots/{slot_id}", "appointments", auth=True, roles=("doctor",)),
    Route("POST", "/doctor/leave", "appointments", auth=True, roles=("doctor",)),
    Route("GET", "/doctor/patients/{patient_id}/records", "records", auth=True, roles=("doctor",)),
    Route("POST", "/doctor/patients/{patient_id}/visits", "records", auth=True, roles=("doctor",)),
    Route("GET", "/staff/appointments", "appointments", auth=True, roles=("staff", "admin"), names=True),
    # medical records (a patient's own, read-only)
    Route("GET", "/records", "records", auth=True, roles=PATIENT),
    Route("GET", "/records/labs", "records", auth=True, roles=PATIENT),
    Route("GET", "/records/medications", "records", auth=True, roles=PATIENT),
    Route("GET", "/records/allergies", "records", auth=True, roles=PATIENT),
    Route("GET", "/records/visits", "records", auth=True, roles=PATIENT),
    # billing: a patient's own bills and cover; staff and admins create invoices and record payments
    Route("GET", "/invoices", "billing", auth=True, roles=PATIENT),
    Route("GET", "/invoices/{invoice_id}", "billing", auth=True, roles=PATIENT),
    Route("GET", "/insurance", "billing", auth=True, roles=PATIENT),
    Route("GET", "/billing/summary", "billing", auth=True, roles=PATIENT),
    Route("GET", "/staff/invoices", "billing", auth=True, roles=("staff", "admin"), names=True),
    Route("POST", "/staff/invoices", "billing", auth=True, roles=("staff", "admin")),
    Route("POST", "/staff/invoices/{invoice_id}/payments", "billing", auth=True, roles=("staff", "admin")),
    # AI assistant (patients)
    Route("POST", "/chat", "agent", auth=True, roles=PATIENT),
]
