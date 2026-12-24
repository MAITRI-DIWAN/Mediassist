"""Test wiring: build real service apps in-process and connect them the way production connects them (over HTTP)."""
import json

import httpx
from fastapi.testclient import TestClient

from common.http import INTERNAL_HEADER, PATIENT_HEADER
from common.config import INTERNAL_TOKEN
from services.agent.bot import build_bot
from services.agent.clients.appointments import AppointmentsClient
from services.agent.main import create_app as create_agent_app
from services.appointments.main import create_app as create_appointments_app
from services.appointments.store import Store
from services.billing.main import create_app as create_billing_app
from services.billing.store import Store as BillingStore
from services.records.lookup import AppointmentsLookup
from services.records.main import create_app as create_records_app
from services.records.store import Store as RecordsStore
from services.agent.clients.billing import BillingClient
from services.agent.clients.records import RecordsClient
from services.gateway.main import create_app as create_gateway_app
from services.gateway.store import DEMO_USERS_FILE, AuthStore
from tests.fakes import RuleLLM

INTERNAL = {INTERNAL_HEADER: INTERNAL_TOKEN}


def as_patient(patient_id: str) -> dict:
    """Headers an internal caller (the gateway) would send for an authenticated patient."""
    return {**INTERNAL, PATIENT_HEADER: patient_id}


def appointments_client(store: Store | None = None):
    """AppointmentsClient bound to a REAL appointments service app (fresh data unless a store is given)."""
    store = store or Store()
    return AppointmentsClient(http=TestClient(create_appointments_app(store))), store


def make_bot(llm=None, store: Store | None = None, records: RecordsStore | None = None, billing: BillingStore | None = None):
    client, store = appointments_client(store)
    llm = llm or RuleLLM()
    rc = RecordsClient(http=TestClient(create_records_app(records or RecordsStore())))
    bc = BillingClient(http=TestClient(create_billing_app(billing or BillingStore())))
    return build_bot(llm, client, rc, bc), store, llm


CSRF = {"X-Requested-By": "mediassist"}   # what the real frontend sends on every request
DEMO_USERS = {u["email"]: u for u in json.loads(DEMO_USERS_FILE.read_text(encoding="utf-8"))}
PATIENT_A, PATIENT_AB, PATIENT_C = "patient.a@mediassist.test", "patient.ab@mediassist.test", "patient.c@mediassist.test"
ADMIN, STAFF, DOCTOR = "admin@mediassist.test", "staff@mediassist.test", "doctor.iyer@mediassist.test"
# patient ids the demo accounts map to (the seed data in the appointments service uses the same ids)
PATIENT_IDS = {PATIENT_A: "patient-001", PATIENT_AB: "patient-002", PATIENT_C: "patient-003"}


class Stack:
    """gateway -> (agent, appointments), all real apps in-process, plus a seeded account database."""

    def __init__(self, llm=None, store: Store | None = None, limiters=None):
        self.store = store or Store()
        self.records_store, self.billing_store = RecordsStore(), BillingStore()
        self.llm = llm or RuleLLM()
        self.auth_store = AuthStore()
        self.auth_store.seed_demo_users()
        appt_app = create_appointments_app(self.store)
        client = AppointmentsClient(http=TestClient(appt_app))
        records_app = create_records_app(self.records_store, AppointmentsLookup(http=TestClient(appt_app)))
        billing_app = create_billing_app(self.billing_store)
        agent_app = create_agent_app(bot=build_bot(self.llm, client, RecordsClient(http=TestClient(records_app)),
                                                   BillingClient(http=TestClient(billing_app))))
        self.app = create_gateway_app(
            appointments=httpx.AsyncClient(transport=httpx.ASGITransport(app=appt_app), base_url="http://appointments"),
            agent=httpx.AsyncClient(transport=httpx.ASGITransport(app=agent_app), base_url="http://agent"),
            records=httpx.AsyncClient(transport=httpx.ASGITransport(app=records_app), base_url="http://records"),
            billing=httpx.AsyncClient(transport=httpx.ASGITransport(app=billing_app), base_url="http://billing"),
            auth_store=self.auth_store,
            limiters=limiters,
        )

    def client(self, email: str | None = None, *, csrf: bool = True) -> TestClient:
        """A browser-like client (own cookie jar). Pass an e-mail to sign in as that demo account."""
        c = TestClient(self.app, headers=CSRF if csrf else {})
        if email:
            r = c.post("/auth/login", json={"email": email, "password": DEMO_USERS[email]["password"]})
            assert r.status_code == 200, r.text
        return c


def make_stack(llm=None, store: Store | None = None, limiters=None) -> Stack:
    return Stack(llm, store, limiters)
