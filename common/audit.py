"""Audit log. Never store raw PHI: log labels, ids, and hashes only."""
import hashlib
import json
import logging
import time

log = logging.getLogger("mediassist.audit")


def _configure() -> None:
    """Give the audit logger its own handler. Without this, INFO records are dropped under uvicorn (root = WARNING)."""
    if log.handlers:
        return
    from common.config import AUDIT_LOG_FILE

    log.setLevel(logging.INFO)
    log.propagate = False
    handler = logging.FileHandler(AUDIT_LOG_FILE, encoding="utf-8") if AUDIT_LOG_FILE else logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))  # the message is already one JSON object per line
    log.addHandler(handler)


_configure()


def _h(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def audit(event: str, *, agent: str | None = None, service: str | None = None,
          patient_id: str | None = None, text: str | None = None, **fields) -> dict:
    """`agent` names the agent that acted; `service` names a non-agent service. Free text is stored as a hash."""
    rec = {"ts": time.time(), "event": event, "agent": agent, "service": service, "patient_id": patient_id, **fields}
    if text is not None:
        rec["text_hash"] = _h(text)
    log.info(json.dumps(rec, default=str))
    return rec
