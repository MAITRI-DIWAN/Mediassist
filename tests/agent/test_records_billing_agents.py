"""Records and billing agents, end to end against the real services (in-process)."""
from services.agent.core.session import Session, chat_turn
from tests.helpers import make_bot


def ask(msg, pid="patient-001"):
    bot, _, llm = make_bot()
    return chat_turn(bot, Session(patient_id=pid), msg), llm


def test_records_shows_labs_from_the_service_not_from_the_model():
    res, _ = ask("show my lab results")
    assert res.agent == "records" and "LDL cholesterol 148 mg/dL (high)" in res.reply and "Hemoglobin 13.8" in res.reply
    assert "not a medical diagnosis" in res.reply


def test_records_scoped_to_the_signed_in_patient():
    res, _ = ask("show my lab results", pid="patient-002")
    assert "Vitamin D" in res.reply and "LDL" not in res.reply
    res, _ = ask("show my lab results", pid="patient-003")
    assert "no lab results on file" in res.reply


def test_records_medications_allergies_visits_overview():
    assert "Atorvastatin 10 mg" in ask("what medications am I on")[0].reply
    assert "[stopped]" in ask("what medications am I on")[0].reply
    assert "Penicillin" in ask("what allergies do I have")[0].reply
    assert "Dr. Meera Iyer" in ask("show my past visit")[0].reply
    r = ask("show my records")[0].reply
    assert all(w in r for w in ("lab results", "medicines", "allergies", "past visits"))


def test_interpretation_dosing_and_diagnosis_questions_are_caught_in_code():
    from services.agent.agents.records import _ADVICE
    for q in ("what does my LDL result mean", "should I stop my medication", "is my lab result dangerous",
              "what dose of atorvastatin should I take", "do I have diabetes from my labs", "is this normal",
              "can I skip my tablet tonight", "please diagnose me", "is it safe to take with ibuprofen"):
        assert _ADVICE.search(q), q
    for q in ("show my lab results", "what allergies do I have", "what medications am I on", "show my past visits"):
        assert not _ADVICE.search(q), q


def test_records_agent_declines_advice_even_if_the_model_misses_it():
    from services.agent.agents.records import RecordsAgent, NO_ADVICE
    from services.agent.core.state import AgentState
    from tests.helpers import make_bot as mb
    bot, _, llm = mb()
    agent: RecordsAgent = bot.agents["records"]
    res = agent.run(AgentState(patient_id="patient-001", user_message="should I stop taking my atorvastatin?"))
    assert res.reply == NO_ADVICE and llm.calls == []     # decided in code: the model was never asked


def test_records_service_down_is_a_calm_message():
    from fastapi.testclient import TestClient
    import httpx
    from services.agent.agents.records import RecordsAgent
    from services.agent.clients.records import RecordsClient
    from services.agent.core.state import AgentState
    from tests.fakes import RuleLLM

    def boom(request):
        raise httpx.ConnectError("down")
    agent = RecordsAgent(RuleLLM(), RecordsClient(http=httpx.Client(transport=httpx.MockTransport(boom), base_url="http://x")))
    res = agent.run(AgentState(patient_id="patient-001", user_message="show my lab results"))
    assert "unavailable" in res.reply and "148" not in res.reply


def test_billing_balance_invoices_and_insurance():
    r = ask("how much do I owe")[0]
    assert r.agent == "billing" and "2,400.00" in r.reply and "inv-1002" in r.reply and "inv-1001" not in r.reply
    r = ask("show my invoice")[0].reply
    assert "inv-1001" in r and "paid" in r
    r = ask("what does my insurance cover")[0].reply
    assert "80%" in r and "4821" in r and "decided by your insurer" in r
    assert "nothing to pay" in ask("how much do I owe", pid="patient-003")[0].reply


def test_billing_is_scoped_and_cannot_pay():
    r = ask("how much do I owe", pid="patient-002")[0].reply
    assert "inv-1003" in r and "inv-1002" not in r
    r = ask("I want to pay my bill", pid="patient-001")[0].reply
    assert "billing desk" in r
