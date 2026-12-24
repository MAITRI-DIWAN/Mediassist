"""HTTP client for the records service. The agent never reads records directly; the service decides what this patient may see."""
import httpx

from common.config import RECORDS_TIMEOUT, RECORDS_URL
from services.agent.clients.base import ServiceClient
from services.agent.core.tools import ToolContext

UNAVAILABLE = "Your medical records are unavailable right now. Please try again in a moment."


class RecordsClient(ServiceClient):
    unavailable = UNAVAILABLE

    def __init__(self, http: httpx.Client | None = None, base_url: str = RECORDS_URL, timeout: float = RECORDS_TIMEOUT):
        super().__init__(base_url, timeout, http)

    def overview(self, ctx: ToolContext) -> dict:
        return self._call("GET", "/records", ctx)

    def labs(self, ctx: ToolContext) -> list[dict]:
        return self._call("GET", "/records/labs", ctx)

    def medications(self, ctx: ToolContext) -> list[dict]:
        return self._call("GET", "/records/medications", ctx)

    def allergies(self, ctx: ToolContext) -> list[dict]:
        return self._call("GET", "/records/allergies", ctx)

    def visits(self, ctx: ToolContext) -> list[dict]:
        return self._call("GET", "/records/visits", ctx)
