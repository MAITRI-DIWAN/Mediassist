"""Deterministic yes/no detection for confirmations. Never delegated to the LLM."""
import re

YES = re.compile(r"^\s*(yes|y|yeah|yep|confirm|confirmed|ok|okay|sure|go ahead|please do)\b[.!\s]*$", re.I)
NO = re.compile(r"^\s*(no|n|nope|cancel|stop|never ?mind|don'?t)\b[.!\s]*$", re.I)


def is_yes(text: str) -> bool:
    return bool(YES.match(text or ""))


def is_no(text: str) -> bool:
    return bool(NO.match(text or ""))


def is_yes_no(text: str) -> bool:
    return is_yes(text) or is_no(text)
