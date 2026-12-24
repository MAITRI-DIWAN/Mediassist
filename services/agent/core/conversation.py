"""Small conversation-state helpers shared by agents (deterministic, no LLM)."""
import re

# Appears in every triage reply that asks the patient questions. Also used to count intake rounds.
INTAKE_MARKER = "To help me assess better"

# Appears in every doctor-matching reply that asks the patient a question.
MATCH_MARKER = "To match you with the right doctor"

# Which agent asks questions with which marker (used by `followup_agent`).
FOLLOWUP_MARKERS = {"triage": INTAKE_MARKER, "doctor_matching": MATCH_MARKER}

# A reply that clearly asks for something else should not be treated as an answer to an agent's questions.
_OTHER_INTENT = re.compile(
    r"\b(book(ing)?|appointments?|slots?|cancel(l?ing)?|re-?schedul\w*|invoices?|bills?|billing|insurance|payments?|"
    r"reports?|lab results?|prescriptions?)\b",
    re.I,
)


def intake_rounds(history: list[dict]) -> int:
    """How many times triage already asked intake questions (counted from its own replies)."""
    return sum(1 for t in history if t.get("role") == "assistant" and INTAKE_MARKER in t.get("text", ""))


def followup_agent(history: list[dict], last_agent: str | None, message: str) -> str | None:
    """The agent that just asked the patient questions, when this message looks like the answer (else None).
    Answers go straight back to that agent instead of through a router model that could lose the thread."""
    if last_agent not in FOLLOWUP_MARKERS or not history or _OTHER_INTENT.search(message):
        return None
    last = history[-1]
    if last.get("role") == "assistant" and FOLLOWUP_MARKERS[last_agent] in last.get("text", ""):
        return last_agent
    return None
