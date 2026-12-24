"""Regression tests for the medium-priority fixes: chat limits, body size, triage output, redaction, provider guard."""
import asyncio

import pytest

from services.agent.agents.triage import TriageAgent
from services.agent.core.llm import GeminiLLM, redact
from services.agent.core.state import AgentState
from services.gateway import auth
from services.gateway.main import BodyLimitMiddleware
from tests.fakes import triage_out
from tests.helpers import PATIENT_A, PATIENT_C, make_stack


# ---------------------------------------------------------------- chat limits
def _limits(minute):
    return {"login_account": auth.RateLimiter(5, 300), "login_ip": auth.RateLimiter(20, 300),
            "register": auth.RateLimiter(3, 3600), "chat_minute": auth.RateLimiter(minute, 60),
            "chat_day": auth.RateLimiter(100, 86400)}


def test_chat_is_limited_per_account_not_globally():
    s = make_stack(limiters=_limits(2))
    a, b = s.client(PATIENT_A), s.client(PATIENT_C)
    assert a.post("/chat", json={"message": "hello"}).status_code == 200
    assert a.post("/chat", json={"message": "hello"}).status_code == 200
    r = a.post("/chat", json={"message": "hello"})
    assert r.status_code == 429 and int(r.headers["retry-after"]) >= 1
    assert b.post("/chat", json={"message": "hello"}).status_code == 200   # another patient is unaffected
    assert a.get("/appointments").status_code == 200                       # non-chat calls are not counted


def test_blocked_chat_does_not_reach_the_agent():
    s = make_stack(limiters=_limits(1))
    a = s.client(PATIENT_A)
    a.post("/chat", json={"message": "hello"})
    calls = len(s.llm.calls) if hasattr(s.llm, "calls") else None
    assert a.post("/chat", json={"message": "hello"}).status_code == 429
    if calls is not None:
        assert len(s.llm.calls) == calls


# ---------------------------------------------------------------- body size
def _run(mw, headers, chunks):
    sent, queue = [], [{"type": "http.request", "body": c, "more_body": i < len(chunks) - 1} for i, c in enumerate(chunks)]

    async def receive():
        return queue.pop(0) if queue else {"type": "http.disconnect"}

    async def send(m):
        sent.append(m)

    asyncio.run(mw({"type": "http", "headers": headers}, receive, send))
    return sent


def test_declared_oversize_is_rejected_without_calling_the_app():
    called = []

    async def app(scope, receive, send):
        called.append(1)

    sent = _run(BodyLimitMiddleware(app, 100), [(b"content-length", b"101")], [b"x"])
    assert sent[0]["status"] == 413 and not called


def test_streamed_oversize_is_rejected_even_with_no_content_length():
    async def app(scope, receive, send):
        while (await receive()).get("more_body"):
            pass
        await send({"type": "http.response.start", "status": 200, "headers": []})

    sent = _run(BodyLimitMiddleware(app, 100), [], [b"x" * 60, b"x" * 60])
    assert sent[0]["status"] == 413


def test_small_body_passes_through():
    async def app(scope, receive, send):
        await receive()
        await send({"type": "http.response.start", "status": 200, "headers": []})

    assert _run(BodyLimitMiddleware(app, 100), [(b"content-length", b"5")], [b"hello"])[0]["status"] == 200


# ---------------------------------------------------------------- triage data carries no raw model text
def test_triage_api_data_has_no_free_model_text():
    class LLM:
        def structured(self, *, system, user, schema):
            return triage_out(status="assessed", urgency="routine", reasoning="take ibuprofen 400 mg",
                              recommended_next_step="See a doctor within a few days.",
                              self_care_tips=["take paracetamol"], warning_signs=["you probably have the flu"],
                              suggested_specialty="general")

    res = TriageAgent(LLM()).run(AgentState(patient_id="patient-001", user_message="I have had a mild headache"))
    blob = str(res.data).lower()
    assert "ibuprofen" not in blob and "paracetamol" not in blob and "flu" not in blob
    assert "ibuprofen" not in res.reply.lower()            # and the reply guard still works
    assert res.data["urgency"] == "routine" and "output_blocked" in res.data


# ---------------------------------------------------------------- redaction and provider guard
def test_redact_removes_obvious_identifiers_but_keeps_slot_ids_and_dates():
    out = redact("mail me at jane.doe@example.com or call +91 98765 43210, card 4111111111111111")
    assert "jane.doe" not in out and "98765" not in out and "4111" not in out
    keep = "slot-201: general with Dr. Meera Iyer on 2026-12-18 09:30"
    assert redact(keep) == keep


def test_gemini_payload_is_redacted():
    llm = GeminiLLM(api_key="k", model="m")
    p = llm._payload("system", "my email is a.b@example.org", type("S", (), {"model_json_schema": staticmethod(dict)}))
    assert "a.b@example.org" not in str(p) and "[email]" in str(p)


def test_gemini_needs_explicit_approval_outside_dev(monkeypatch):
    import common.config as cfg
    import services.agent.core.llm as llm_mod

    monkeypatch.setattr(cfg, "PROVIDER", "gemini")
    monkeypatch.setattr(cfg, "IS_DEV", False)
    monkeypatch.setattr(cfg, "EXTERNAL_LLM_APPROVED", False)
    with pytest.raises(RuntimeError, match="EXTERNAL_LLM_APPROVED"):
        llm_mod.get_llm()
    monkeypatch.setattr(cfg, "EXTERNAL_LLM_APPROVED", True)
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    assert isinstance(llm_mod.get_llm(), GeminiLLM)
