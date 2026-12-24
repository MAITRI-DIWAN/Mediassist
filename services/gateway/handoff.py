"""Turning "the assistant handed this to a person" into a queue entry, without keeping what the patient wrote.

The reason is a FIXED label built from structured fields the agent returns (urgency, red-flag labels, error markers), never
from message text. Staff open the case, contact the patient, and record what happened.
"""
import threading

from common import mailer
from common.audit import audit
from common.config import FRONTEND_URL, HANDOFF_ALERT_EMAIL

def classify(agent: str, data: dict) -> tuple[str, str]:
    """(kind, reason) for a chat answer that has handoff_to_human set."""
    flags = [str(f) for f in (data.get("red_flags") or []) if isinstance(f, str)][:5]
    if data.get("urgency") == "emergency" or flags:
        return "emergency", "Possible emergency" + (f": {', '.join(f.replace('_', ' ') for f in flags)}" if flags else " (assessed by the assistant)")
    if data.get("error"):
        return "technical", "The assistant had a technical problem and could not help"
    if data.get("available") is False:
        return "other", f"Asked for something the assistant cannot do yet ({str(data.get('intent', 'unknown'))[:30]})"
    if data.get("needs_human"):
        return "clinical", "The assistant asked for a clinician to review this"
    return "other", "The assistant passed this to staff"


def record_from_chat(store, patient_id: str, agent: str, data: dict) -> None:
    """Called after a chat turn with handoff_to_human. Never raises: a queue problem must not break the patient's answer."""
    try:
        kind, reason = classify(agent, data)
        case_id, is_new = store.record_handoff(patient_id, kind, reason, agent)
        audit("handoff.created" if is_new else "handoff.repeated", service="gateway", patient_id=patient_id,
              case_id=case_id, kind=kind)
        if is_new and kind == "emergency" and HANDOFF_ALERT_EMAIL:
            # No patient details in the mail: it only says that someone is waiting.
            threading.Thread(target=mailer.send_mail, daemon=True, args=(
                HANDOFF_ALERT_EMAIL, "MediAssist: an emergency handoff is waiting",
                f"The assistant passed a possible emergency to staff. Open the queue now:\n{FRONTEND_URL}/staff/handoffs\n")).start()
    except Exception as e:  # noqa: BLE001
        audit("handoff.record_failed", service="gateway", patient_id=patient_id, error=type(e).__name__)
