"""Shared HTTP client for talking to another MediAssist service from the agent service.

Every method returns the service's JSON, raises ToolError with a patient-safe message on a rule violation (4xx), and raises
ToolError("... unavailable ...") when the service cannot be reached (network/5xx), so an agent degrades gracefully
instead of crashing. The patient identity is forwarded in headers; the service decides what that patient may see.
"""
import httpx

from common.http import internal_headers
from services.agent.core.tools import ToolContext, ToolError


class ServiceClient:
    unavailable = "That system is unavailable right now. Please try again in a moment."

    def __init__(self, base_url: str, timeout: float, http: httpx.Client | None = None):
        # `http` can be injected (tests pass a Starlette TestClient bound to the real service app).
        self._http = http or httpx.Client(base_url=base_url, timeout=timeout)

    def _call(self, method: str, path: str, ctx: ToolContext, **kwargs):
        try:
            res = self._http.request(method, path, headers=internal_headers(ctx.patient_id), **kwargs)
        except httpx.HTTPError:
            raise ToolError(self.unavailable) from None
        if res.status_code >= 500:
            raise ToolError(self.unavailable)
        if res.status_code >= 400:
            try:
                detail = res.json().get("detail")
            except ValueError:
                detail = None
            raise ToolError(detail if isinstance(detail, str) else "That request could not be completed.")
        return res.json()
