"""HTTP client for the billing service (read-only from the agent: it can show bills, never change them)."""
import httpx

from common.config import BILLING_TIMEOUT, BILLING_URL
from services.agent.clients.base import ServiceClient
from services.agent.core.tools import ToolContext

UNAVAILABLE = "Billing is unavailable right now. Please try again in a moment."


class BillingClient(ServiceClient):
    unavailable = UNAVAILABLE

    def __init__(self, http: httpx.Client | None = None, base_url: str = BILLING_URL, timeout: float = BILLING_TIMEOUT):
        super().__init__(base_url, timeout, http)

    def summary(self, ctx: ToolContext) -> dict:
        return self._call("GET", "/billing/summary", ctx)
