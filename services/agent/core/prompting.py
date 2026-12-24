"""Helpers that put untrusted text into prompts safely."""


def clean(text: str) -> str:
    """Stop user text from closing/opening our delimiter tags."""
    return (text or "").replace("</", "< /").replace("<user_message", "< user_message")


def user_block(text: str) -> str:
    return f"<user_message>\n{clean(text)}\n</user_message>"


def history_block(history: list[dict], n: int = 6) -> str:
    """Last n turns as a labelled transcript; empty string if none."""
    turns = history[-n:]
    if not turns:
        return ""
    lines = [f"{t['role']}: {clean(t['text'])[:500]}" for t in turns]
    return "<conversation>\n" + "\n".join(lines) + "\n</conversation>\n\n"
