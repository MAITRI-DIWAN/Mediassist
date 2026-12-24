"""HTTP client for the appointments service. The agent never touches appointment data directly."""
import httpx

from common.config import APPOINTMENTS_TIMEOUT, APPOINTMENTS_URL
from services.agent.clients.base import ServiceClient
from services.agent.core.tools import ToolContext

UNAVAILABLE = "The scheduling system is unavailable right now. Please try again in a moment."


class AppointmentsClient(ServiceClient):
    unavailable = UNAVAILABLE

    def __init__(self, http: httpx.Client | None = None, base_url: str = APPOINTMENTS_URL, timeout: float = APPOINTMENTS_TIMEOUT):
        super().__init__(base_url, timeout, http)

    def list_slots(self, ctx: ToolContext, specialty: str | None = None, date: str | None = None,
                   doctor_id: str | None = None) -> list[dict]:
        params = {k: v for k, v in {"specialty": specialty, "date": date, "doctor_id": doctor_id}.items() if v}
        return self._call("GET", "/slots", ctx, params=params)

    def list_doctors(self, ctx: ToolContext, specialty: str | None = None, q: str | None = None) -> list[dict]:
        """Doctors (with their next open slot), optionally for one speciality."""
        params = {k: v for k, v in {"specialty": specialty, "q": q}.items() if v}
        return self._call("GET", "/doctors", ctx, params=params)

    def my_appointments(self, ctx: ToolContext) -> list[dict]:
        return self._call("GET", "/appointments", ctx)

    def book_slot(self, ctx: ToolContext, slot_id: str, confirmed: bool = False) -> dict:
        return self._call("POST", "/appointments", ctx, json={"slot_id": slot_id}, params={"dry_run": not confirmed})

    def cancel_appointment(self, ctx: ToolContext, slot_id: str, confirmed: bool = False) -> dict:
        return self._call("DELETE", f"/appointments/{slot_id}", ctx, params={"dry_run": not confirmed})

    def reschedule_appointment(self, ctx: ToolContext, slot_id: str, new_slot_id: str, confirmed: bool = False) -> dict:
        return self._call("POST", f"/appointments/{slot_id}/reschedule", ctx,
                          json={"new_slot_id": new_slot_id}, params={"dry_run": not confirmed})
