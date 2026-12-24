"""Deterministic sanity checks on self-reported vitals. LLMs tend to accept impossible numbers; code does not."""
import re
from dataclasses import dataclass

# Long unit spellings (tolerates typos such as "calcius"/"celcius"); safe without extra context.
_C_LONG = r"(?:°\s*c\b|degrees?\s*c\w*|deg\s*c\w*|c(?:[ae]l[cs]i?us|entigrade))"
_F_LONG = r"(?:°\s*f\b|degrees?\s*f\w*|deg\s*f\w*|f(?:ah?renh?[ei]+t))"
# A bare "c"/"f" after a number ("30 f" can mean female!) only counts when the message talks about temperature.
_C_BARE = r"c\b"
_F_BARE = r"f\b"
_CONTEXT = re.compile(r"\b(fever|temp|temperature|thermometer)\b", re.I)
_NUM = r"(\d{2,3}(?:\.\d)?)"

_PLAUSIBLE = {"C": (30.0, 43.0), "F": (86.0, 109.5)}  # survivable human body temperature ranges


@dataclass(frozen=True)
class TemperatureProblem:
    value: float
    unit: str  # "C" | "F"

    @property
    def question(self) -> str:
        name = "Celsius" if self.unit == "C" else "Fahrenheit"
        return (f"A body temperature of {self.value:g} degrees {name} isn't possible, so I want to be sure I "
                "understood. What did the thermometer show, and was it in °C or °F?")


def implausible_temperature(text: str) -> TemperatureProblem | None:
    """First clearly impossible body temperature mentioned in `text`, if any."""
    text = text or ""
    has_context = bool(_CONTEXT.search(text))
    for unit, long_re, bare_re in (("C", _C_LONG, _C_BARE), ("F", _F_LONG, _F_BARE)):
        pattern = long_re if not has_context else f"(?:{long_re}|{bare_re})"
        for m in re.finditer(rf"{_NUM}\s*{pattern}", text, re.I):
            value = float(m.group(1))
            lo, hi = _PLAUSIBLE[unit]
            if not lo <= value <= hi:
                return TemperatureProblem(value, unit)
    return None
