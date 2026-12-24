"""LLM client abstraction. Structured output via forced tool use."""
import json
import re
from typing import Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


# Best-effort removal of obvious direct identifiers before text leaves our network (third-party model).
# It does NOT make free text anonymous (names and places can remain): see the data-agreement note in the README.
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"(?<![\w:/-])(?:\+\d{1,3}[ .-]?)?(?:\(\d{2,4}\)|\d{2,4})[ .-]?\d{3,4}[ .-]?\d{3,4}(?![\w:/-])"
                    r"|(?<!\d)\d{5}[ -]?\d{5}(?!\d)")
_LONG_ID = re.compile(r"(?<![\w-])\d{9,}(?![\w-])")  # card, national-id or record numbers


def redact(text: str) -> str:
    text = _EMAIL.sub("[email]", text)
    text = _PHONE.sub("[phone]", text)
    return _LONG_ID.sub("[number]", text)


class LLMClient(Protocol):
    def structured(self, *, system: str, user: str, schema: type[T]) -> T: ...


class OllamaLLM:
    """Local Ollama via /api/chat with JSON-schema constrained output. No key, no cost."""

    def __init__(self, model: str | None = None, host: str | None = None, timeout: float = 120):
        from common.config import OLLAMA_HOST, OLLAMA_MODEL

        self._model = model or OLLAMA_MODEL
        self._host = (host or OLLAMA_HOST).rstrip("/")
        self._timeout = timeout

    def structured(self, *, system: str, user: str, schema: type[T]) -> T:
        import json
        import urllib.request

        payload = {
            "model": self._model,  # ignore per-call cloud model names
            "stream": False,
            "format": schema.model_json_schema(),
            "keep_alive": "30m",  # keep the model loaded between messages (reloading is the slowest part)
            "options": {"temperature": 0, "num_predict": 700, "num_ctx": 4096},  # cap answer length and memory
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        req = urllib.request.Request(
            f"{self._host}/api/chat",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=self._timeout) as r:
            body = json.load(r)
        return schema.model_validate_json(body["message"]["content"])


class GeminiLLM:
    """Google Gemini via REST (generateContent) with JSON-schema constrained output.

    Some models (e.g. the `antigravity-*` previews) reject a separate system instruction and/or JSON mode. We detect
    each error once, remember it, and fall back: fold the system prompt into the user message, and/or ask for JSON in
    the prompt and extract + validate it ourselves.
    """

    BASE = "https://generativelanguage.googleapis.com/v1beta"
    NO_SYSTEM_ERROR = "Developer instruction is not enabled"
    NO_JSON_ERROR = "JSON mode is not enabled"

    def __init__(self, api_key: str | None = None, model: str | None = None, timeout: float = 60):
        import os

        from common.config import GEMINI_MODEL

        self._key = api_key or os.getenv("GEMINI_API_KEY")
        if not self._key:
            raise RuntimeError("GEMINI_API_KEY is not set")
        self._model = model or GEMINI_MODEL
        self._timeout = timeout
        self._merge_system = False  # set when the model refuses systemInstruction
        self._plain_json = False    # set when the model refuses JSON mode

    def _payload(self, system: str, user: str, schema: type[T]) -> dict:
        user = redact(user)  # conversation text goes to a third party: strip obvious identifiers first
        text = f"{system}\n\n{user}" if self._merge_system else user
        config: dict = {"temperature": 0}
        if self._plain_json:
            text += ("\n\nRespond with ONLY one JSON object (no prose, no markdown fences) that conforms to this "
                     f"JSON Schema:\n{json.dumps(schema.model_json_schema())}")
        else:
            config |= {"responseMimeType": "application/json", "responseJsonSchema": schema.model_json_schema()}
        payload: dict = {"contents": [{"role": "user", "parts": [{"text": text}]}], "generationConfig": config}
        if not self._merge_system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        return payload

    def structured(self, *, system: str, user: str, schema: type[T]) -> T:
        import time
        import urllib.error
        import urllib.request

        attempt = 0
        while True:
            req = urllib.request.Request(
                f"{self.BASE}/models/{self._model}:generateContent",
                data=json.dumps(self._payload(system, user, schema)).encode(),
                headers={"Content-Type": "application/json", "x-goog-api-key": self._key},  # header, not URL
            )
            try:
                with urllib.request.urlopen(req, timeout=self._timeout) as r:
                    body = json.load(r)
                break
            except urllib.error.HTTPError as e:
                detail = e.read().decode(errors="replace")
                if e.code == 400 and self.NO_SYSTEM_ERROR in detail and not self._merge_system:
                    self._merge_system = True  # retry once with the system prompt inside the user message
                    continue
                if e.code == 400 and self.NO_JSON_ERROR in detail and not self._plain_json:
                    self._plain_json = True  # retry once asking for JSON in the prompt instead
                    continue
                if e.code in (429, 500, 503) and attempt < 4:
                    time.sleep(2 ** attempt)  # 1,2,4,8s backoff for rate limit / overload
                    attempt += 1
                    continue
                # Surface Google's error text, never the key.
                raise RuntimeError(f"Gemini HTTP {e.code}: {detail[:300]}") from None
        try:
            parts = body["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts if not p.get("thought"))  # skip any "thinking" parts
        except (KeyError, IndexError):
            raise RuntimeError(f"Gemini returned no content: {str(body)[:300]}") from None
        return schema.model_validate_json(_extract_json(text) if self._plain_json else text)


def _extract_json(text: str) -> str:
    """Pull the JSON object out of a free-text answer (tolerates ``` fences and surrounding prose)."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise RuntimeError(f"Model did not return JSON: {text.strip()[:200]!r}")
    return text[start:end + 1]


def get_llm() -> "LLMClient":
    from common.config import PROVIDER

    if PROVIDER == "gemini":
        from common.config import EXTERNAL_LLM_APPROVED, IS_DEV

        if not (IS_DEV or EXTERNAL_LLM_APPROVED):
            raise RuntimeError(
                "MEDIASSIST_PROVIDER=gemini sends patient text to a third party. Outside dev, set "
                "EXTERNAL_LLM_APPROVED=true only after your privacy owner has signed off the data agreement "
                "(or use MEDIASSIST_PROVIDER=ollama).")
        return GeminiLLM()
    return OllamaLLM()
