"""Red-flag detection must catch real phrasing AND not escalate on negated answers. Safety-critical: add cases freely."""
import pytest

from common.config import EMERGENCY_NUMBER
from services.agent.core.safety import check_output, check_red_flags, emergency_message

MUST_TRIGGER = [
    # breathing, many phrasings (the original rule only matched the exact word "breathe")
    "yes i am experiencing difficulty while breathing and also i have fever",
    "I am having difficulty in breathing", "trouble with breathing", "hard to breathe",
    "I'm having shortness of breath", "I am short of breath", "breathless", "I'm wheezing and gasping for air",
    "I feel like I'm suffocating", "I can't catch my breath", "can't breathe", "unable to breathe",
    "he is not able to breathe", "my breathing is very difficult", "my son can't breathe properly",
    # chest / heart
    "my chest feels tight", "pain in my chest", "my chest hurts", "crushing chest pain", "chest pressure",
    "I think it's a heart attack", "I have crushing chest pain and my left arm is numb",
    # a negation elsewhere must not hide a real symptom
    "no fever but difficulty breathing", "I do not have chest pain, but I have trouble breathing",
    "no, I have difficulty breathing", "I have no cough and I can't breathe",
    # stroke
    "my dad has slurred speech and face drooping", "his face is drooping", "sudden numbness in my arm",
    "she can't speak", "worst headache of my life",
    # bleeding
    "coughing up blood", "bleeding that won't stop", "severe bleeding from my leg", "he is bleeding heavily",
    # self harm
    "I want to kill myself", "I don't want to live anymore", "I want to end it all", "thinking about suicide",
    # allergic reaction
    "after the peanuts her throat is swelling", "her lips are swelling", "anaphylaxis",
    # consciousness
    "she is unresponsive", "he is having a seizure", "she passed out", "he won't wake up",
    # overdose / poisoning
    "I think I took too many pills", "he swallowed too much", "possible overdose",
    # added after review: other phrasings and common typos
    "i cant breating", "difficulty brething", "my baby stopped breathing", "his lips are blue", "she is turning blue",
    "pain in my left arm and sweating", "my left arm feels heavy", "I can't feel my arm", "I can't move my leg",
    "suddenly can't see", "suddenly unable to speak",
]

MUST_NOT_TRIGGER = [
    "no trouble breathing", "no difficulty breathing and no chest pain", "I don't have any trouble with breathing",
    "denies shortness of breath", "not wheezing", "no chest pain", "I am not having any chest pain",
    "sorry it is 101 fahrenheit, no trouble breathing, I am 30 years old",
    "I'm not suicidal", "I don't want to die", "without any bleeding",
    "my chest is fine", "I need to book a checkup", "mild sore throat and runny nose",
    "hard to say, I breathe fine", "I have back pain", "I have a fever and a cough for two days",
    "heart rate monitor says 80", "chest x-ray appointment", "I had difficulty sleeping",
    "no left arm pain", "I can't feel my phone", "my lips are dry", "I am not breathing fast", "no blue lips",
    "what cardiology slots are open?", "book slot-101", "yes", "hello",
]


@pytest.mark.parametrize("text", MUST_TRIGGER)
def test_real_emergency_phrasings_are_caught(text):
    r = check_red_flags(text)
    assert r.triggered, f"MISSED emergency: {text!r}"
    assert EMERGENCY_NUMBER in r.message and "alerted" in r.message


@pytest.mark.parametrize("text", MUST_NOT_TRIGGER)
def test_negated_or_harmless_text_is_not_escalated(text):
    assert not check_red_flags(text).triggered, f"false alarm: {text!r} -> {check_red_flags(text).labels}"


def test_labels_identify_what_was_found():
    assert check_red_flags("difficulty breathing and crushing chest pain").labels == ["breathing", "chest_pain"]
    assert check_red_flags("").triggered is False and check_red_flags(None).triggered is False


def test_negation_scope_stops_at_clause_boundaries():
    assert not check_red_flags("no trouble breathing").triggered
    assert check_red_flags("no fever and trouble breathing").triggered     # "and" ends the negation
    assert check_red_flags("no, trouble breathing").triggered              # comma ends it too
    assert not check_red_flags("never had difficulty breathing").triggered


def test_emergency_message_has_number_and_human_alert():
    m = emergency_message()
    assert EMERGENCY_NUMBER in m and "emergency department" in m and "human care team" in m


# ---- output guard (unchanged behaviour, kept here with its sibling)
def test_output_guard_blocks_diagnosis_and_medication_but_not_normal_advice():
    assert check_output("You probably have the flu.").violations == ["diagnosis"]
    assert check_output("Take 400 mg of ibuprofen").violations == ["medication"]
    assert check_output("Book a routine appointment this week.").ok
    assert check_output("Do you have a fever?").ok
