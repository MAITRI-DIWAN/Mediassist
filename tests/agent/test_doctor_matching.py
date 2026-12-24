"""Doctor-matching agent against the REAL appointments service (real doctors and slots)."""
import httpx

from services.agent.agents.doctor_matching import MAX_QUESTIONS, DoctorMatchingAgent, MatchOutput, _rank
from services.agent.clients.appointments import AppointmentsClient
from services.agent.core.conversation import MATCH_MARKER
from services.agent.core.session import Session, chat_turn
from services.agent.core.state import AgentState
from tests.helpers import appointments_client, make_bot


class FakeLLM:
    def __init__(self, out):
        self.out, self.prompts = out, []

    def structured(self, *, system, user, schema):
        self.prompts.append(user)
        return self.out


def st(msg, history=None):
    return AgentState(patient_id="patient-001", user_message=msg, history=history or [])


def agent(out):
    client, store = appointments_client()
    return DoctorMatchingAgent(FakeLLM(out), client), store


def match(**kw):
    return MatchOutput(**{"specialty": "orthopedics", "reasoning": "Joint problems are handled by orthopedics.", **kw})


def test_lists_real_doctors_of_the_speciality_and_offers_to_book_the_earliest_opening():
    a, store = agent(match())
    res = a.run(st("my knee hurts when I climb stairs"))
    assert "Dr. Sana Qureshi" in res.reply and "Dr. Vikram Sethi" in res.reply and "not a medical diagnosis" in res.reply
    assert res.data["specialty"] == "orthopedics" and set(res.data["doctors"]) == {"doc-05", "doc-06"}
    assert res.pending == {"agent": "scheduling", "action": "book", "id": "slot-401"}     # earliest orthopedics opening
    assert 'Reply "yes"' in res.reply and store.get_slot("slot-401")["booked_by"] is None  # an offer books nothing


def test_language_preference_ranks_matching_doctors_first():
    a, _ = agent(match(specialty="general", preferred_language="Gujarati"))
    res = a.run(st("a general doctor who speaks Gujarati"))
    assert res.data["doctors"][0] == "doc-02"                      # Dr. Rohan Mehta speaks Gujarati; Dr. Iyer does not
    assert res.reply.index("Dr. Rohan Mehta") < res.reply.index("Dr. Meera Iyer")


def test_unmatched_language_is_stated_honestly_and_everyone_is_still_shown():
    a, _ = agent(match(specialty="cardiology", preferred_language="French"))
    res = a.run(st("a heart doctor who speaks French"))
    assert "None of our cardiology doctors list French" in res.reply and "Dr. Kavita Nair" in res.reply


def test_campus_preference_is_a_tiebreak_not_a_filter():
    doctors = [
        {"name": "A", "languages": ["English"], "location": "Riverfront Campus", "next_available": {"start": "2027-01-10 09:00"}},
        {"name": "B", "languages": ["English"], "location": "Vadodara Campus", "next_available": {"start": "2027-01-12 09:00"}},
    ]
    ranked, _ = _rank(doctors, None, "vadodara")
    assert [d["name"] for d in ranked] == ["B", "A"]               # preferred campus first, nobody dropped
    ranked, _ = _rank(doctors, None, None)
    assert [d["name"] for d in ranked] == ["A", "B"]               # otherwise earliest opening first


def test_doctors_without_openings_sort_last():
    doctors = [{"name": "Busy", "languages": [], "location": "x", "next_available": None},
               {"name": "Free", "languages": [], "location": "x", "next_available": {"start": "2027-02-01 09:00"}}]
    assert [d["name"] for d in _rank(doctors, None, None)[0]] == ["Free", "Busy"]


def test_asks_one_clarifying_question_when_unsure_then_gives_up_gracefully():
    out = MatchOutput(specialty="none", reasoning="", needs_clarification=True, clarifying_question="Who is the visit for?")
    a, _ = agent(out)
    first = a.run(st("find me a doctor"))
    assert MATCH_MARKER in first.reply and "Who is the visit for?" in first.reply and first.pending is None
    asked = {"role": "assistant", "text": f"{MATCH_MARKER}:\n- q"}
    after_limit = a.run(st("not sure", [asked, {"role": "user", "text": "a"}, asked, {"role": "user", "text": "b"}]))
    assert MAX_QUESTIONS == 2 and MATCH_MARKER not in after_limit.reply
    assert after_limit.data["specialty"] == "general" and "Dr. Meera Iyer" in after_limit.reply   # falls back to General Medicine


def test_a_blocked_or_empty_clarifying_question_is_replaced_with_a_safe_one():
    a, _ = agent(MatchOutput(specialty="none", reasoning="", needs_clarification=True,
                             clarifying_question="Take 500 mg of ibuprofen first, then answer: who is it for?"))
    res = a.run(st("find me a doctor"))
    assert "ibuprofen" not in res.reply and "Who is the appointment for" in res.reply


def test_reasoning_with_a_diagnosis_is_replaced_by_a_neutral_sentence():
    a, _ = agent(match(reasoning="You probably have arthritis."))
    res = a.run(st("knee pain"))
    assert "probably have" not in res.reply and "good place to start" in res.reply


def test_directory_unavailable_is_reported_not_crashed():
    dead = AppointmentsClient(http=httpx.Client(base_url="http://127.0.0.1:9", timeout=0.5))
    res = DoctorMatchingAgent(FakeLLM(match()), dead).run(st("knee pain"))
    assert "unavailable" in res.reply.lower() and res.pending is None and res.data["doctors"] == []


def test_speciality_with_no_doctors_hands_over_to_staff():
    client, store = appointments_client()
    with store.session() as db:                                    # remove all neurology doctors' slots/doctors for the test
        from services.appointments.models import DoctorRow, SlotRow
        db.query(SlotRow).filter(SlotRow.specialty_key == "neurology").delete()
        db.query(DoctorRow).filter(DoctorRow.specialty_key == "neurology").delete()
        db.commit()
    res = DoctorMatchingAgent(FakeLLM(match(specialty="neurology")), client).run(st("migraines"))
    assert "couldn't find doctors" in res.reply and res.pending is None


# ---------------------------------------------------------------- through the orchestrator (routing, follow-ups, booking)
def test_routing_matching_then_yes_books_the_offered_slot():
    bot, store, llm = make_bot()
    sess = Session(patient_id="patient-001")
    r1 = chat_turn(bot, sess, "Which doctor should I see for my skin rash?")
    assert r1.agent == "doctor_matching" and "Dr. Arjun Bhatt" in r1.reply
    r2 = chat_turn(bot, sess, "yes")
    assert r2.agent == "scheduling" and "Booked" in r2.reply and store.get_slot("slot-301")["booked_by"] == "patient-001"


def test_answers_to_a_matching_question_go_straight_back_to_matching():
    bot, _, llm = make_bot()
    sess = Session(patient_id="patient-001")
    r1 = chat_turn(bot, sess, "find me a doctor")
    assert MATCH_MARKER in r1.reply
    r2 = chat_turn(bot, sess, "it is for my 5 year old child")
    assert r2.agent == "doctor_matching" and "Dr. Priya Menon" in r2.reply
    assert [n for n, _ in llm.calls].count("RouteDecision") == 1          # only the first message needed the router


def test_changing_topic_during_matching_questions_is_routed_normally():
    bot, _, llm = make_bot()
    sess = Session(patient_id="patient-001")
    chat_turn(bot, sess, "find me a doctor")
    res = chat_turn(bot, sess, "actually show me my appointments")
    assert res.agent == "scheduling"


def test_an_emergency_while_matching_still_escalates_to_triage():
    bot, _, _ = make_bot()
    res = chat_turn(bot, Session(patient_id="patient-001"), "which doctor should I see, I have crushing chest pain")
    assert res.agent == "triage" and res.handoff_to_human and res.pending is None
