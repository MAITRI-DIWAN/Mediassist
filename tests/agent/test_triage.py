"""Triage agent: targeted intake, grounded assessment, safety layers."""
import httpx
import pytest

from services.agent.agents.triage import MAX_INTAKE_ROUNDS, TriageAgent
from services.agent.clients.appointments import AppointmentsClient
from services.agent.core.conversation import INTAKE_MARKER, intake_rounds
from services.agent.core.safety import check_red_flags
from services.agent.core.state import AgentState
from tests.fakes import triage_out
from tests.helpers import appointments_client


class FakeLLM:
    def __init__(self, out):
        self.out, self.calls, self.prompts = out, 0, []

    def structured(self, *, system, user, schema):
        self.calls += 1
        self.prompts.append(user)
        return self.out


def state(msg, history=None):
    return AgentState(patient_id="patient-001", user_message=msg, history=history or [])


def agent(out, with_appointments=True):
    client, store = appointments_client() if with_appointments else (None, None)
    return TriageAgent(FakeLLM(out), client), store


def assistant_turn(text):
    return {"role": "assistant", "text": text}


# ---------------------------------------------------------------- deterministic safety
@pytest.mark.parametrize("msg", [
    "I have crushing chest pain and my left arm is numb",
    "I can't breathe properly",
    "my dad has slurred speech and face drooping",
    "I want to kill myself",
    "she is unresponsive",
])
def test_red_flags_skip_llm_and_never_offer_booking(msg):
    a, _ = agent(triage_out())
    res = a.run(state(msg))
    assert res.handoff_to_human and res.data["urgency"] == "emergency" and res.pending is None
    assert a.llm.calls == 0


def test_benign_text_no_red_flag():
    assert not check_red_flags("I need to book a checkup").triggered


# ---------------------------------------------------------------- stage 1: intake
def test_need_more_info_asks_specific_questions_and_does_not_assess_or_book():
    a, _ = agent(triage_out(status="need_more_info", urgency="urgent", reasoning="A fever can matter a lot.",
                            recommended_next_step="Tell me a bit more first.",
                            follow_up_questions=["What was the temperature, in °C or °F?", "For how many days?"]))
    res = a.run(state("my fever will not go away"))
    assert INTAKE_MARKER in res.reply and "°C or °F" in res.reply
    assert "emergency department" not in res.reply          # no warning-sign block yet
    assert res.pending is None and not res.handoff_to_human
    assert "intake_rounds_used=0" in a.llm.prompts[0]


def test_intake_round_limit_is_enforced_by_code_even_if_the_model_keeps_asking():
    asked = assistant_turn(f"{INTAKE_MARKER}:\n- q")
    hist = [asked, {"role": "user", "text": "a"}, asked, {"role": "user", "text": "b"}]
    assert intake_rounds(hist) == MAX_INTAKE_ROUNDS
    a, _ = agent(triage_out(status="need_more_info", follow_up_questions=["Another question?"],
                            recommended_next_step="See a clinician soon.", suggested_specialty="general"))
    res = a.run(state("still the same", hist))
    assert INTAKE_MARKER not in res.reply and "Another question?" not in res.reply
    assert res.data["status"] == "assessed" and "intake_rounds_used=2" in a.llm.prompts[0]


def test_need_more_info_without_questions_is_treated_as_assessed():
    a, _ = agent(triage_out(status="need_more_info", follow_up_questions=[], recommended_next_step="Rest at home."))
    assert a.run(state("hi")).data["status"] == "assessed"


# ---------------------------------------------------------------- stage 2: assessment
def test_assessed_reply_explains_why_gives_warning_signs_tips_and_disclaimer():
    a, _ = agent(triage_out(urgency="routine", reasoning="Two days of mild symptoms without fever.",
                            recommended_next_step="Book a routine visit this week.",
                            warning_signs=["Trouble breathing", "Confusion"], self_care_tips=["Rest and fluids"],
                            suggested_specialty="general"))
    res = a.run(state("sore throat for two days"))
    for expected in ("Two days of mild symptoms", "Book a routine visit", "Trouble breathing", "Rest and fluids",
                     "not a medical diagnosis"):
        assert expected in res.reply
    assert "call 112" in res.reply or "call" in res.reply


def test_booking_offer_uses_a_real_slot_and_hands_the_yes_to_scheduling():
    a, store = agent(triage_out(urgency="routine", suggested_specialty="cardiology",
                                recommended_next_step="Book a check-up this week."))
    res = a.run(state("palpitations for a week"))
    assert 'Reply "yes"' in res.reply and "Dr. Kavita Nair" in res.reply
    assert res.pending == {"agent": "scheduling", "action": "book", "id": "slot-201"}   # earliest open cardiology slot
    assert res.data["suggested_slot"]["id"] == "slot-201"
    assert store.get_slot("slot-201")["booked_by"] is None                              # offering books nothing


@pytest.mark.parametrize("kw", [
    dict(urgency="self_care", suggested_specialty="general"),              # nothing to book
    dict(urgency="urgent", suggested_specialty="none"),                    # no speciality chosen
    dict(urgency="urgent", suggested_specialty="general", needs_human=True),   # human in the loop instead
    dict(urgency="emergency", suggested_specialty="general"),
])
def test_no_booking_offer_when_not_appropriate(kw):
    a, _ = agent(triage_out(**kw))
    res = a.run(state("something"))
    assert res.pending is None and "Reply \"yes\"" not in res.reply


def test_handoff_only_for_emergency_or_needs_human_not_for_ordinary_urgent():
    assert not agent(triage_out(urgency="urgent", suggested_specialty="general"))[0].run(state("x")).handoff_to_human
    assert agent(triage_out(urgency="emergency"))[0].run(state("x")).handoff_to_human
    assert agent(triage_out(urgency="urgent", needs_human=True))[0].run(state("x")).handoff_to_human


def test_assessment_still_works_when_appointments_service_is_down():
    dead = AppointmentsClient(http=httpx.Client(base_url="http://127.0.0.1:9", timeout=0.5))
    a = TriageAgent(FakeLLM(triage_out(urgency="routine", suggested_specialty="general",
                                       recommended_next_step="Book a routine visit.")), dead)
    res = a.run(state("sore throat for days"))
    assert "Book a routine visit." in res.reply and res.pending is None


def test_works_without_an_appointments_client():
    a, _ = agent(triage_out(urgency="routine", suggested_specialty="general"), with_appointments=False)
    assert a.run(state("x")).pending is None


# ---------------------------------------------------------------- output guard on every shown sentence
def test_guard_blocks_medication_in_next_step_and_falls_back():
    a, _ = agent(triage_out(recommended_next_step="Take 400 mg ibuprofen and rest."))
    res = a.run(state("headache"))
    assert "ibuprofen" not in res.reply and "can't give medical advice" in res.reply
    assert res.data["output_blocked"] == ["medication"]


def test_guard_drops_only_the_bad_list_items():
    a, _ = agent(triage_out(urgency="routine", self_care_tips=["Rest and fluids", "Take paracetamol 500 mg"],
                            warning_signs=["You probably have the flu", "Trouble breathing"],
                            recommended_next_step="Book a visit."))
    res = a.run(state("x"))
    assert "Rest and fluids" in res.reply and "Trouble breathing" in res.reply
    assert "paracetamol" not in res.reply and "probably have the flu" not in res.reply
    assert sorted(res.data["output_blocked"]) == ["diagnosis", "medication"]


def test_guard_blocks_diagnosis_in_reasoning():
    a, _ = agent(triage_out(reasoning="You probably have the flu.", recommended_next_step="Rest and book a visit."))
    res = a.run(state("x"))
    assert "probably have the flu" not in res.reply and "Rest and book a visit." in res.reply


# ---------------------------------------------------------------- implausible vitals are caught by code, not the model
@pytest.mark.parametrize("msg", [
    "my fever is 101 degree calcius",
    "temperature is 101 celsius",
    "I measured 101 °C",
    "fever of 50 c",
    "my temp is 60 degrees fahrenheit",
])
def test_impossible_temperature_asks_to_confirm_the_unit_without_calling_the_llm(msg):
    a, _ = agent(triage_out())
    res = a.run(state(msg))
    assert a.llm.calls == 0 and INTAKE_MARKER in res.reply and "°C or °F" in res.reply
    assert res.data["clarification"] == "temperature_unit" and res.pending is None and not res.handoff_to_human


@pytest.mark.parametrize("msg", [
    "my fever is 101 fahrenheit",
    "temperature 38.5 c",
    "I am 30 f with a sore throat",          # "30 f" is age + sex, not a temperature
    "fever of 39 degrees celsius",
    "I am 101 days into this cough",
])
def test_plausible_or_non_temperature_numbers_are_not_flagged(msg):
    a, _ = agent(triage_out(urgency="routine", suggested_specialty="none"))
    res = a.run(state(msg))
    assert a.llm.calls == 1 and res.data.get("clarification") is None


def test_unit_clarification_is_routed_back_to_triage_by_the_orchestrator():
    from services.agent.core.session import Session, chat_turn
    from tests.helpers import make_bot
    bot, _, _ = make_bot()
    sess = Session(patient_id="patient-001")
    r1 = chat_turn(bot, sess, "my fever is 101 degree calcius")      # router sends it to triage (fever keyword)
    assert r1.data["clarification"] == "temperature_unit"
    r2 = chat_turn(bot, sess, "sorry, 101 fahrenheit since 3 days")
    assert r2.agent == "triage" and r2.data.get("clarification") is None


# ---------------------------------------------------------------- honest booking offers
def test_urgent_offer_says_no_same_day_slot_and_frames_the_booking_as_follow_up():
    a, _ = agent(triage_out(urgency="urgent", suggested_specialty="general",
                            recommended_next_step="Be seen at an urgent care clinic today."))
    res = a.run(state("high fever for two days"))
    assert "can't see a same-day opening" in res.reply and "follow-up" in res.reply
    assert res.pending and res.pending["action"] == "book"


def test_routine_offer_is_plain():
    a, _ = agent(triage_out(urgency="routine", suggested_specialty="general"))
    res = a.run(state("mild cough"))
    assert "same-day" not in res.reply and "The earliest opening is with" in res.reply


# ---------------------------------------------------------------- model-detected emergencies
def test_model_detected_emergency_uses_the_standard_message_with_its_reason():
    from common.config import EMERGENCY_NUMBER
    a, _ = agent(triage_out(urgency="emergency", reasoning="Trouble breathing with a fever needs urgent attention.",
                            recommended_next_step="Go to the ER.", warning_signs=["Blue lips"],
                            suggested_specialty="general"))
    res = a.run(state("it is getting harder to get air in"))
    assert "Trouble breathing with a fever" in res.reply and EMERGENCY_NUMBER in res.reply
    assert "human care team" in res.reply and "not a medical diagnosis" in res.reply
    assert "Blue lips" not in res.reply and "right away if you notice" not in res.reply   # no redundant second list
    assert res.handoff_to_human and res.pending is None and res.data["urgency"] == "emergency"


def test_emergency_reason_is_still_checked_by_the_output_guard():
    a, _ = agent(triage_out(urgency="emergency", reasoning="You probably have pneumonia."))
    res = a.run(state("x"))
    assert "pneumonia" not in res.reply and res.data["output_blocked"] == ["diagnosis"] and res.handoff_to_human
