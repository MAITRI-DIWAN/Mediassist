"""A deterministic stand-in for a real LLM: decides by keywords, so end-to-end flows can be tested offline."""
import re

from services.agent.agents.doctor_matching import MatchOutput
from services.agent.agents.billing import BillingRequest
from services.agent.agents.orchestrator import RouteDecision
from services.agent.agents.records import RecordsRequest
from services.agent.agents.scheduling import SchedulingIntent
from services.agent.agents.triage import TriageOutput


def triage_out(**kw) -> TriageOutput:
    """A valid TriageOutput with sensible defaults; override any field."""
    base = dict(status="assessed", urgency="routine", reasoning="", recommended_next_step="See a clinician.",
                suggested_specialty="none")
    return TriageOutput(**{**base, **kw})


class RuleLLM:
    def __init__(self):
        self.calls: list[tuple[str, str]] = []  # (schema name, user prompt)

    def structured(self, *, system, user, schema):
        self.calls.append((schema.__name__, user))
        msg = re.search(r"<user_message>\n(.*?)\n</user_message>", user, re.S).group(1).lower()
        if schema is RouteDecision:
            if any(w in msg for w in ("which doctor", "find me a", "recommend a doctor", "who should i see", "specialist")):
                return RouteDecision(intent="doctor_matching")
            if any(w in msg for w in ("book", "slot", "appointment", "cancel", "reschedule", "move")):
                return RouteDecision(intent="scheduling")
            if any(w in msg for w in ("pain", "cough", "throat", "fever", "rash")):
                return RouteDecision(intent="triage")
            if any(w in msg for w in ("owe", "invoice", "insurance", "my bill", "pay ")):
                return RouteDecision(intent="billing")
            if any(w in msg for w in ("lab", "medic", "allerg", "my records", "past visit")):
                return RouteDecision(intent="records")
            return RouteDecision(intent="general")
        if schema is MatchOutput:
            topics = [("cardiology", ("heart", "chest", "blood pressure")), ("dermatology", ("skin", "rash", "acne")),
                      ("orthopedics", ("knee", "joint", "bone", "back pain")), ("pediatrics", ("child", "baby", "kid", "toddler")),
                      ("neurology", ("migraine", "headache", "dizzy")), ("general", ("fever", "cough", "check-up", "checkup"))]
            spec = next((k for k, words in topics if any(w in msg for w in words)), None)
            language = next((l for l in ("malayalam", "gujarati", "tamil", "hindi", "kannada") if l in msg), None)
            if spec is None:
                return MatchOutput(specialty="none", reasoning="", needs_clarification=True,
                                   clarifying_question="Who is the appointment for, and what is the problem?")
            return MatchOutput(specialty=spec, reasoning=f"Your description fits {spec}.", preferred_language=language)
        if schema is TriageOutput:
            if "intake_rounds_used=0" in user and not any(w in msg for w in ("days", "since", "week")):
                return triage_out(status="need_more_info", reasoning="I'd like to understand this better.",
                                  recommended_next_step="Tell me a little more.",
                                  follow_up_questions=["How long has this lasted?"])
            return triage_out(reasoning="You described a mild, lasting symptom.",
                              recommended_next_step="Book a routine visit this week.",
                              warning_signs=["Trouble breathing"], self_care_tips=["Rest and drink fluids"],
                              suggested_specialty="general")
        if schema is SchedulingIntent:
            ids = re.findall(r"slot-\d+", msg)
            if "reschedule" in msg or "move" in msg:
                return SchedulingIntent(action="reschedule", target_id=ids[0] if ids else None,
                                        new_target_id=ids[1] if len(ids) > 1 else None)
            if "cancel" in msg:
                return SchedulingIntent(action="cancel", target_id=ids[0] if ids else None)
            if "book" in msg:
                return SchedulingIntent(action="book", target_id=ids[0] if ids else None)
            if "what appointments" in msg:
                return SchedulingIntent(action="my_appointments")
            if "slots" in msg:
                date = re.search(r"\d{4}-\d{2}-\d{2}", msg)
                spec = next((s for s in ("cardiology", "dermatology", "general") if s in msg), None)
                return SchedulingIntent(action="list_slots", specialty=spec, date=date.group(0) if date else None)
            return SchedulingIntent(action="unclear")
        if schema is RecordsRequest:
            topic = next((t for t, words in (("labs", ("lab", "blood test")), ("medications", ("medic", "pill")), ("allergies", ("allerg",)),
                                             ("visits", ("visit",)), ("overview", ("records", "history"))) if any(w in msg for w in words)), "unclear")
            return RecordsRequest(topic=topic, wants_advice=("mean" in msg or "should i" in msg))
        if schema is BillingRequest:
            topic = ("insurance" if "insurance" in msg or "cover" in msg else "balance" if "owe" in msg else
                     "invoices" if "invoice" in msg or "bill" in msg else "unclear")
            return BillingRequest(topic=topic)
        raise AssertionError(f"unexpected schema {schema}")
