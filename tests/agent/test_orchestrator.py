from services.agent.agents.orchestrator import Orchestrator, RouteDecision
from services.agent.agents.triage import TriageAgent
from services.agent.core.safety import check_output
from services.agent.core.state import AgentState
from tests.fakes import triage_out


class FakeLLM:
    """Returns a canned object per requested schema."""

    def __init__(self, intent="general", triage=None):
        self.intent = intent
        self.triage = triage or triage_out()
        self.calls = []

    def structured(self, *, system, user, schema):
        self.calls.append(schema.__name__)
        if schema is RouteDecision:
            return RouteDecision(intent=self.intent)
        return self.triage


def st(msg):
    return AgentState(patient_id="patient-001", user_message=msg)


def make(llm):
    return Orchestrator(llm, {"triage": TriageAgent(llm)})


def test_red_flag_bypasses_router_llm():
    llm = FakeLLM(intent="billing")
    res = make(llm).run(st("I have severe chest pain"))
    assert res.agent == "triage" and res.handoff_to_human
    assert "RouteDecision" not in llm.calls


def test_routes_to_triage():
    llm = FakeLLM(intent="triage")
    res = make(llm).run(st("I have a mild cough"))
    assert res.agent == "triage"
    assert llm.calls == ["RouteDecision", "TriageOutput"]


def test_general_reply_no_specialist():
    res = make(FakeLLM(intent="general")).run(st("hello"))
    assert res.agent == "orchestrator" and "MediAssist" in res.reply


def test_missing_agent_hands_off_to_human():
    res = make(FakeLLM(intent="scheduling")).run(st("book me an appointment"))
    assert res.handoff_to_human and res.data["available"] is False


def test_output_guard_blocks_medication_advice():
    bad = triage_out(recommended_next_step="Take 400 mg ibuprofen and rest.")
    res = make(FakeLLM(intent="triage", triage=bad)).run(st("I have a headache"))
    assert "ibuprofen" not in res.reply
    assert "can't give medical advice" in res.reply
    assert res.data["output_blocked"] == ["medication"]


def test_output_guard_blocks_diagnosis():
    assert check_output("You probably have the flu.").violations == ["diagnosis"]
    assert check_output("Book a routine appointment this week.").ok
