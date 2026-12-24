"""API gateway: the single public entry point.
Run: python -m uvicorn services.gateway.main:app --port 8000

Responsibilities: accounts and sessions (login, roles), strip/overwrite identity headers so clients cannot spoof them,
add the internal token, route to the owning service, enforce body size, correlate with X-Request-ID, and turn
downstream failures into safe, generic errors.
"""
import asyncio
import re
import uuid
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from common import mailer
from common.audit import audit
from common.config import (
    AGENT_TIMEOUT, AGENT_URL, APPOINTMENTS_TIMEOUT, APPOINTMENTS_URL, BILLING_TIMEOUT, BILLING_URL, GATEWAY_DATABASE_URL, IS_DEV, MFA_ENFORCED, MFA_ROLES,
    RECORDS_TIMEOUT, RECORDS_URL, SEED_DEMO_USERS,
)
from common.http import REQUEST_ID_HEADER, internal_headers
from services.gateway import handoff
from services.gateway.auth import RateLimiter
from services.gateway.routes import ROUTES, Route
from services.gateway.routes_auth import csrf_ok, current_user, make_limiters, router as auth_router
from services.gateway.routes_handoff import router as handoff_router
from services.gateway.store import AuthStore

MAX_BODY_BYTES = 64 * 1024
MAX_CONCURRENT_CHATS = 8   # each chat turn holds a worker thread for up to AGENT_TIMEOUT: cap how many run at once


class _BodyTooLarge(Exception):
    pass


class BodyLimitMiddleware:
    """Reject oversized bodies BEFORE they are read into memory: by Content-Length when the client declares one,
    and by counting bytes as they stream in when it does not (chunked uploads, or a client that lies)."""

    def __init__(self, app, max_bytes: int = MAX_BODY_BYTES):
        self.app, self.max = app, max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        declared = dict(scope["headers"]).get(b"content-length")
        too_big = False
        try:
            too_big = declared is not None and int(declared) > self.max
        except ValueError:
            too_big = True
        started = False
        seen = 0

        async def counting_receive():
            nonlocal seen
            msg = await receive()
            if msg["type"] == "http.request":
                seen += len(msg.get("body", b""))
                if seen > self.max:
                    raise _BodyTooLarge
            return msg

        async def tracking_send(msg):
            nonlocal started
            started = started or msg["type"] == "http.response.start"
            await send(msg)

        try:
            if too_big:
                raise _BodyTooLarge
            await self.app(scope, counting_receive, tracking_send)
        except _BodyTooLarge:
            if not started:
                await JSONResponse({"detail": "Request too large."}, status_code=413)(scope, receive, send)
_REQ_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")


def _err(status: int, detail: str, request_id: str, retry_after: int | None = None) -> JSONResponse:
    headers = {REQUEST_ID_HEADER: request_id}
    if retry_after:
        headers["Retry-After"] = str(retry_after)
    return JSONResponse({"detail": detail}, status_code=status, headers=headers)


def create_app(
    appointments: httpx.AsyncClient | None = None,
    agent: httpx.AsyncClient | None = None,
    records: httpx.AsyncClient | None = None,
    billing: httpx.AsyncClient | None = None,
    auth_store: AuthStore | None = None,
    limiters: dict[str, RateLimiter] | None = None,
) -> FastAPI:
    """Downstream clients and the account store can be injected (tests bind them to in-process apps / in-memory DBs)."""
    owns_clients = appointments is None and agent is None and records is None and billing is None
    owns_store = auth_store is None

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        mailer.check_configured()  # outside dev: refuse to run without a real mail server
        if owns_clients:
            app.state.clients = {
                "appointments": httpx.AsyncClient(base_url=APPOINTMENTS_URL, timeout=APPOINTMENTS_TIMEOUT),
                "agent": httpx.AsyncClient(base_url=AGENT_URL, timeout=AGENT_TIMEOUT),
                "records": httpx.AsyncClient(base_url=RECORDS_URL, timeout=RECORDS_TIMEOUT),
                "billing": httpx.AsyncClient(base_url=BILLING_URL, timeout=BILLING_TIMEOUT),
            }
        if owns_store:
            app.state.auth_store = AuthStore(GATEWAY_DATABASE_URL)
            if SEED_DEMO_USERS:
                app.state.auth_store.seed_demo_users()  # only into an EMPTY database
            if not IS_DEV:
                off = app.state.auth_store.deactivate_demo_accounts()
                if off:
                    audit("startup.demo_accounts_deactivated", service="gateway", count=off)
            app.state.auth_store.purge_expired_sessions()
        yield
        if owns_clients:
            for c in app.state.clients.values():
                await c.aclose()
        if owns_store:
            app.state.auth_store.dispose()

    app = FastAPI(title="MediAssist Gateway", version="0.2.0", lifespan=lifespan)
    app.state.clients = {"appointments": appointments, "agent": agent, "records": records, "billing": billing}
    app.state.auth_store = auth_store
    app.state.limiters = limiters or make_limiters(lambda: app.state.auth_store.engine)
    app.state.chat_slots = asyncio.Semaphore(MAX_CONCURRENT_CHATS)
    app.add_middleware(BodyLimitMiddleware)
    app.include_router(auth_router)
    app.include_router(handoff_router)

    async def forward(request: Request, route: Route) -> Response:
        incoming = request.headers.get(REQUEST_ID_HEADER, "")
        rid = incoming if _REQ_ID.match(incoming) else uuid.uuid4().hex

        user = None
        if route.auth:
            user = await run_in_threadpool(current_user, request)  # the DB lookup must not block the event loop
            if user is None:
                return _err(401, "Please sign in to continue.", rid)
            if route.roles and user["role"] not in route.roles:
                return _err(403, "You do not have access to this.", rid)
            if not csrf_ok(request):
                return _err(403, "Missing or invalid request header.", rid)
            if MFA_ENFORCED and user["role"] in MFA_ROLES and not user["mfa_enabled"]:
                return _err(403, "Set up two-factor authentication first.", rid)

        chat_slot = None
        if route.target == "agent":
            # Per-account usage caps (the model is paid per call): a short burst limit and a daily limit.
            limits = [request.app.state.limiters[n] for n in ("chat_minute", "chat_day") if n in request.app.state.limiters]
            for limiter in limits:
                ok, retry = await run_in_threadpool(limiter.allowed, user["id"])  # may hit the database
                if not ok:
                    return _err(429, "You are sending messages too quickly. Please wait a moment.", rid, retry)
            for limiter in limits:
                await run_in_threadpool(limiter.record_failure, user["id"])  # counts every attempt
            chat_slot = request.app.state.chat_slots
            if chat_slot.locked():
                return _err(503, "The assistant is busy. Please try again in a moment.", rid, 5)

        if request.app.state.clients.get(route.target) is None:  # a service this gateway was not given: unavailable, not a crash
            return _err(503, "The service is temporarily unavailable. Please try again.", rid)
        body = await request.body()
        if len(body) > MAX_BODY_BYTES:
            return _err(413, "Request too large.", rid)

        # Fresh header set: nothing the client sent (X-Patient-Id, X-Internal-Token, the session cookie...) is forwarded.
        headers = internal_headers(user["patient_id"] if user else None, rid,
                                   user["id"] if user else None, user["role"] if user else None,
                                   user["doctor_id"] if user else None)
        if body:
            headers["Content-Type"] = request.headers.get("content-type", "application/json")

        url = request.url.path + (f"?{request.url.query}" if request.url.query else "")
        try:
            if chat_slot is not None:
                async with chat_slot:
                    res = await request.app.state.clients[route.target].request(route.method, url, content=body, headers=headers)
            else:
                res = await request.app.state.clients[route.target].request(route.method, url, content=body, headers=headers)
        except httpx.TimeoutException:
            return _err(504, "The service took too long to respond. Please try again.", rid)
        except httpx.HTTPError:
            return _err(503, "The service is temporarily unavailable. Please try again.", rid)

        if res.status_code >= 500:  # never leak downstream internals
            return _err(502, "The service ran into a problem. Please try again.", rid)
        if route.target == "agent" and res.status_code == 200 and user and user["patient_id"]:
            try:  # a conversation the assistant handed to a person goes into the staff queue
                answer = res.json()
                if answer.get("handoff_to_human"):
                    await run_in_threadpool(handoff.record_from_chat, request.app.state.auth_store, user["patient_id"],
                                            str(answer.get("agent", "unknown")), answer.get("data") or {})
            except (ValueError, AttributeError):
                pass
        if route.names and res.status_code == 200:
            try:
                rows = res.json()
                names = await run_in_threadpool(request.app.state.auth_store.patient_names, [r.get("patient_id") for r in rows])
                for r in rows:
                    r["patient_name"] = names.get(r.get("patient_id")) if r.get("patient_id") else None
                return JSONResponse(rows, headers={REQUEST_ID_HEADER: rid})
            except (ValueError, AttributeError):
                return _err(502, "The service ran into a problem. Please try again.", rid)
        return Response(res.content, status_code=res.status_code, headers={REQUEST_ID_HEADER: rid},
                        media_type=res.headers.get("content-type", "application/json"))

    def make_handler(route: Route):
        async def handler(request: Request):  # only `request`: FastAPI must not see `route` as a request field
            return await forward(request, route)
        return handler

    for r in ROUTES:
        app.add_api_route(r.path, make_handler(r), methods=[r.method], name=f"{r.target}:{r.method} {r.path}")

    @app.get("/health")
    def health():
        return {"service": "gateway", "status": "ok"}

    @app.get("/health/services")
    async def health_services(request: Request):
        """Which internal services are up. Admin only: it tells an outsider what the system is made of."""
        user = await run_in_threadpool(current_user, request)
        if user is None:
            return _err(401, "Please sign in to continue.", uuid.uuid4().hex)
        if user["role"] != "admin":
            return _err(403, "You do not have access to this.", uuid.uuid4().hex)
        out = {"gateway": "ok"}
        for name, client in request.app.state.clients.items():
            if client is None:
                continue
            try:
                r = await client.get("/health")
                out[name] = "ok" if r.status_code == 200 else "degraded"
            except httpx.HTTPError:
                out[name] = "down"
        return out

    return app


app = create_app()
