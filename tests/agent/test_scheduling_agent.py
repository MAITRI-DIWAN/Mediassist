"""SchedulingAgent against the REAL appointments service app (over its HTTP API)."""
import httpx

from services.agent.agents.orchestrator import Orchestrator
from services.agent.agents.scheduling import SchedulingAgent, SchedulingIntent
from services.agent.agents.triage import TriageAgent
from services.agent.clients.appointments import AppointmentsClient
from services.agent.core.state import AgentState
from tests.helpers import appointments_client


class ScriptedLLM:
    def __init__(self, *intents):
        self.queue, self.calls = list(intents), []

    def structured(self, *, system, user, schema):
        self.calls.append(schema.__name__)
        return self.queue.pop(0)


def st(msg, pid="patient-001", pending=None):
    return AgentState(patient_id=pid, user_message=msg, pending=pending)


def agent(*intents):
    client, store = appointments_client()
    return SchedulingAgent(ScriptedLLM(*intents), client), store


def test_book_flow_needs_yes_and_yes_is_not_llm():
    a, store = agent(SchedulingIntent(action="book", target_id="slot-101"))
    r1 = a.run(st("book the 9am general slot"))
    assert r1.pending == {"agent": "scheduling", "action": "book", "id": "slot-101"}
    assert store.get_slot("slot-101")["booked_by"] is None                       # preview wrote nothing
    r2 = a.run(st("yes", pending=r1.pending))
    assert "Booked" in r2.reply and store.get_slot("slot-101")["booked_by"] == "patient-001"
    assert a.llm.calls == ["SchedulingIntent"]                                    # confirmation turn made no LLM call


def test_decline_changes_nothing():
    a, store = agent(SchedulingIntent(action="book", target_id="slot-101"))
    r1 = a.run(st("book slot 101"))
    r2 = a.run(st("no", pending=r1.pending))
    assert r2.pending is None and store.get_slot("slot-101")["booked_by"] is None


def test_model_cannot_cancel_another_patients_appointment():
    a, store = agent(SchedulingIntent(action="cancel", target_id="slot-103"))
    r = a.run(st("cancel slot-103"))
    assert "couldn't find" in r.reply and r.pending is None
    assert store.get_slot("slot-103")["booked_by"] == "patient-002"


def test_unknown_or_missing_ids_give_clear_messages():
    a, _ = agent(SchedulingIntent(action="book", target_id="slot-103"), SchedulingIntent(action="book"))
    assert "no longer available" in a.run(st("book slot-103")).reply
    assert "Which slot" in a.run(st("book it")).reply


def test_list_and_my_appointments_replies():
    a, _ = agent(SchedulingIntent(action="list_slots", specialty="dermatology"),
                 SchedulingIntent(action="my_appointments"))
    assert "slot-301" in a.run(st("derm slots?")).reply
    assert "slot-202" in a.run(st("what do i have booked")).reply


def test_orchestrator_routes_pending_without_router_llm():
    client, store = appointments_client()
    llm = ScriptedLLM()
    bot = Orchestrator(llm, {"scheduling": SchedulingAgent(llm, client)})
    pending = {"agent": "scheduling", "action": "book", "id": "slot-101"}
    res = bot.run(st("yes", pending=pending))
    assert "Booked" in res.reply and llm.calls == [] and store.get_slot("slot-101")["booked_by"] == "patient-001"


def test_red_flag_during_pending_still_escalates():
    client, _ = appointments_client()
    llm = ScriptedLLM()
    bot = Orchestrator(llm, {"scheduling": SchedulingAgent(llm, client), "triage": TriageAgent(llm)})
    pending = {"agent": "scheduling", "action": "book", "id": "slot-101"}
    res = bot.run(st("actually I have severe chest pain", pending=pending))
    assert res.agent == "triage" and res.handoff_to_human


def test_appointments_service_down_is_reported_not_crashed():
    dead = AppointmentsClient(http=httpx.Client(base_url="http://127.0.0.1:9", timeout=0.5))   # nothing listens on :9
    a = SchedulingAgent(ScriptedLLM(SchedulingIntent(action="list_slots")), dead)
    res = a.run(st("what slots are open"))
    assert "unavailable" in res.reply.lower() and res.pending is None


def test_appointments_service_5xx_is_reported():
    def boom(request):
        return httpx.Response(500, json={"detail": "stack trace secrets"})
    client = AppointmentsClient(http=httpx.Client(transport=httpx.MockTransport(boom), base_url="http://x"))
    res = SchedulingAgent(ScriptedLLM(), client).run(st("hi"))
    assert "unavailable" in res.reply.lower() and "secrets" not in res.reply
