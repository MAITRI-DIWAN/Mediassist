"""GeminiLLM request/response handling, tested OFFLINE: urllib's urlopen is replaced by a scripted fake. No network."""
import io
import json
import urllib.error

import pytest
from pydantic import BaseModel

import services.agent.core.llm as llm_module
from services.agent.core.llm import GeminiLLM, _extract_json


class Answer(BaseModel):
    verdict: str


def gemini_reply(text: str, *, thought: str | None = None) -> bytes:
    parts = ([{"text": thought, "thought": True}] if thought else []) + [{"text": text}]
    return json.dumps({"candidates": [{"content": {"parts": parts}}]}).encode()


class FakeResponse:
    def __init__(self, body: bytes):
        self._body = io.BytesIO(body)

    def read(self, *a):
        return self._body.read(*a)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def http_error(code: int, message: str) -> urllib.error.HTTPError:
    body = json.dumps({"error": {"code": code, "message": message}}).encode()
    return urllib.error.HTTPError("http://x", code, message, {}, io.BytesIO(body))


@pytest.fixture
def script(monkeypatch):
    """Queue of outcomes (bytes -> success, exception -> raised). Records every request payload."""
    queue, sent = [], []

    def fake_urlopen(req, timeout=None):
        sent.append({"url": req.full_url, "payload": json.loads(req.data), "headers": dict(req.header_items())})
        outcome = queue.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return FakeResponse(outcome)

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    monkeypatch.setattr("time.sleep", lambda s: None)       # no real backoff delays
    return queue, sent


def client():
    return GeminiLLM(api_key="test-key", model="some-model")


def test_normal_call_uses_system_instruction_and_json_mode_and_header_auth(script):
    queue, sent = script
    queue.append(gemini_reply('{"verdict": "ok"}'))
    out = client().structured(system="SYS", user="USER", schema=Answer)
    assert out == Answer(verdict="ok")
    req = sent[0]
    assert req["url"].endswith("/models/some-model:generateContent") and "key=" not in req["url"]   # key never in URL
    assert req["headers"]["X-goog-api-key"] == "test-key"
    p = req["payload"]
    assert p["systemInstruction"]["parts"][0]["text"] == "SYS" and p["contents"][0]["parts"][0]["text"] == "USER"
    assert p["generationConfig"]["responseMimeType"] == "application/json"
    assert p["generationConfig"]["responseJsonSchema"]["properties"]["verdict"]


def test_thinking_parts_are_ignored(script):
    queue, _ = script
    queue.append(gemini_reply('{"verdict": "ok"}', thought="let me think..."))
    assert client().structured(system="s", user="u", schema=Answer).verdict == "ok"


def test_falls_back_when_system_instruction_is_rejected_and_remembers_it(script):
    queue, sent = script
    queue += [http_error(400, "Developer instruction is not enabled for models/x"), gemini_reply('{"verdict": "a"}'),
              gemini_reply('{"verdict": "b"}')]
    c = client()
    assert c.structured(system="SYS", user="USER", schema=Answer).verdict == "a"
    assert "systemInstruction" not in sent[1]["payload"]
    assert sent[1]["payload"]["contents"][0]["parts"][0]["text"] == "SYS\n\nUSER"      # folded into the user message
    assert c.structured(system="SYS", user="USER", schema=Answer).verdict == "b"
    assert len(sent) == 3 and "systemInstruction" not in sent[2]["payload"]           # no wasted retry the second time


def test_falls_back_to_prompted_json_when_json_mode_is_rejected(script):
    queue, sent = script
    queue += [http_error(400, "JSON mode is not enabled for models/x"),
              gemini_reply('Sure! ```json\n{"verdict": "ok"}\n``` hope that helps')]
    out = client().structured(system="SYS", user="USER", schema=Answer)
    assert out.verdict == "ok"                                                          # extracted from fenced prose
    retry = sent[1]["payload"]
    assert "responseMimeType" not in retry["generationConfig"] and "responseJsonSchema" not in retry["generationConfig"]
    assert "ONLY one JSON object" in retry["contents"][0]["parts"][0]["text"]


def test_both_fallbacks_can_apply_to_the_same_model(script):
    queue, sent = script
    queue += [http_error(400, "Developer instruction is not enabled"), http_error(400, "JSON mode is not enabled"),
              gemini_reply('{"verdict": "ok"}')]
    assert client().structured(system="SYS", user="USER", schema=Answer).verdict == "ok"
    final = sent[2]["payload"]
    assert "systemInstruction" not in final and "responseMimeType" not in final["generationConfig"]
    assert final["contents"][0]["parts"][0]["text"].startswith("SYS\n\nUSER")


@pytest.mark.parametrize("code", [429, 500, 503])
def test_transient_errors_are_retried_with_backoff(script, code):
    queue, sent = script
    queue += [http_error(code, "busy"), http_error(code, "busy"), gemini_reply('{"verdict": "ok"}')]
    assert client().structured(system="s", user="u", schema=Answer).verdict == "ok" and len(sent) == 3


def test_gives_up_after_repeated_transient_errors_without_leaking_the_key(script):
    queue, _ = script
    queue += [http_error(503, "busy")] * 5
    with pytest.raises(RuntimeError) as e:
        client().structured(system="s", user="u", schema=Answer)
    assert "503" in str(e.value) and "test-key" not in str(e.value)


def test_other_client_errors_fail_immediately(script):
    queue, sent = script
    queue.append(http_error(404, "This model is no longer available"))
    with pytest.raises(RuntimeError, match="404"):
        client().structured(system="s", user="u", schema=Answer)
    assert len(sent) == 1


def test_empty_or_non_json_answers_raise_clear_errors(script):
    queue, _ = script
    queue.append(json.dumps({"candidates": []}).encode())
    with pytest.raises(RuntimeError, match="no content"):
        client().structured(system="s", user="u", schema=Answer)


def test_extract_json_handles_fences_prose_and_failure():
    assert json.loads(_extract_json('```json\n{"a": 1}\n```')) == {"a": 1}
    assert json.loads(_extract_json('Here you go: {"a": {"b": 2}} done')) == {"a": {"b": 2}}
    with pytest.raises(RuntimeError, match="did not return JSON"):
        _extract_json("I cannot do that")


def test_missing_api_key_is_a_clear_error(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        GeminiLLM()


def test_module_default_model_comes_from_config():
    from common.config import GEMINI_MODEL
    assert GeminiLLM(api_key="k")._model == GEMINI_MODEL and llm_module.GeminiLLM is GeminiLLM
