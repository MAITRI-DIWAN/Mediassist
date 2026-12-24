"""Deterministic safety layer. Runs BEFORE any LLM call.

Red flags: conservative on purpose (a false alarm is acceptable, a missed emergency is not), but a clearly negated
mention ("no trouble breathing", "denies chest pain") does not trigger, so a patient answering triage's questions is
not escalated by their own "no". Negation only counts within the same clause and the 4 words before the symptom; a
conjunction or punctuation ends it ("no fever, but difficulty breathing" still triggers).
"""
import re
from dataclasses import dataclass

from common.config import EMERGENCY_NUMBER

DISCLAIMER = (
    "This is general information, not a medical diagnosis. "
    "Please consult a qualified clinician for medical advice."
)

# Up to 3 words between two terms; single spaces only so a comma/period ends the phrase ("hard to say, I breathe").
_GAP = r"(?:\s+[\w']+){0,3}?\s+"

_DISTRESS = r"(?:difficult\w*|trouble|hard|harder|struggl\w*|labou?red|short(?:ness)?|painful|heavy|rapid)"
_BREATH = r"(?:br[ea]{1,2}th\w*|breat\w+)"   # also tolerates common typos: "breting", "breating", "brething"
_CHEST = r"(?:chest|heart)"
_CHEST_SYMPTOM = r"(?:pain\w*|pressure|tight\w*|crush\w*|squeez\w*|heav\w*|discomfort|burning|hurt\w*|ache\w*)"

# (label, regex, negatable). negatable=False: the phrase already contains its own negation ("can't breathe").
_PATTERNS: list[tuple[str, str, bool]] = [
    # --- breathing
    ("breathing", rf"\b{_DISTRESS}{_GAP}{_BREATH}\b", True),                       # difficulty (while|in|with) breathing
    ("breathing", rf"\b{_BREATH}\b{_GAP}(?:difficult\w*|hard|labou?red|painful|heavy|fast|rapid)\b", True),
    ("breathing", r"\b(?:breathless\w*|gasp\w*|wheez\w*|suffocat\w*|chok(?:e|es|ed|ing)|out of breath)\b", True),
    ("breathing", rf"\b(?:can'?t|cannot|unable to|not able to|couldn'?t|struggling to){_GAP[:-4]}"
                  rf"(?:\s+(?:catch\s+(?:my|his|her|their)\s+)?{_BREATH})\b", False),
    # --- chest / heart
    ("chest_pain", rf"\b{_CHEST}\b{_GAP}{_CHEST_SYMPTOM}\b", True),                # chest pain / chest feels tight
    ("chest_pain", rf"\b{_CHEST_SYMPTOM}\b{_GAP}(?:in|on|around|across|of)\s+(?:(?:my|the|his|her)\s+)?{_CHEST}\b", True),
    ("chest_pain", r"\bheart attack\b", True),
    ("breathing", r"\b(?:stopped|stops|not|isn'?t)\s+breathing\b(?!\s+(?:fast|hard|heavily|rapidly|much))|\bturning\s+blue\b|\b(?:lips|face|skin)\s+(?:are\s+|is\s+)?blue\b", True),
    ("chest_pain", rf"\bleft\s+arm\b{_GAP}(?:pain\w*|numb\w*|ache\w*|heav\w*|tight\w*|hurt\w*)\b", True),
    ("chest_pain", rf"\b{_CHEST_SYMPTOM}\b{_GAP}(?:in|of)\s+(?:(?:my|the|his|her)\s+)?left\s+arm\b", True),
    # --- stroke
    ("stroke", r"\b(?:face|facial)\s+(?:is\s+)?(?:droop\w*|numb|sagging)|\bdroop\w*\s+(?:face|eye|mouth)", True),
    ("stroke", r"\bslurr?ed\s+speech|\bspeech\s+(?:is\s+)?slurr?ed|\b(?:can'?t|cannot|unable to)\s+speak\b", True),
    ("stroke", r"\bsudden\w*\s+(?:numb\w*|weak\w*|confus\w*|loss of vision|vision loss|trouble)", True),
    ("stroke", r"\b(?:can'?t|cannot|unable to)\s+(?:feel|move|lift)\s+(?:my|his|her|their|the)\s+(?:arm|leg|face|hand)\b|"
               r"\bsuddenly\s+(?:can'?t|cannot|unable to)\s+(?:see|speak|walk|move|talk)\b", False),
    ("stroke", r"\bworst headache\b|\bone side of (?:my|his|her|the) (?:body|face)\b", True),
    # --- bleeding
    ("bleeding", r"\b(?:severe|heavy|uncontrolled|profuse|excessive)\s+bleeding\b|\bwon'?t stop bleeding\b|"
                 r"\bbleeding\s+(?:a lot|heavily|badly|(?:that\s+|which\s+)?(?:won'?t|will not|doesn'?t|does not)\s+stop)\b", True),
    ("bleeding", r"\b(?:coughing|cough(?:ed)? up|vomit\w*|throwing up)\s+(?:up\s+)?blood\b", True),
    # --- self harm
    ("self_harm", r"\b(?:suicid\w*|kill myself|end my life|end it all|take my own life|want to die|"
                  r"don'?t want to live|hurt myself|self[- ]harm)\b", True),
    # --- allergic reaction
    ("anaphylaxis", r"\banaphyla\w*|\bthroat\s+(?:is\s+)?(?:closing|swelling|tight)\b|"
                    r"\b(?:tongue|lips|face)\s+(?:is\s+|are\s+)?swell\w*|\bswollen\s+(?:tongue|throat|lips|face)\b|"
                    r"\bswelling\s+(?:of|in)\s+(?:the\s+|my\s+)?(?:face|lips|tongue|throat)\b", True),
    # --- consciousness
    ("unconscious", r"\bunconscious\b|\bunresponsive\b|\bpassed out\b|\bseizure\w*\b|\bconvuls\w*\b|"
                    r"\b(?:won'?t|not|isn'?t)\s+(?:wake|waking|responding)\b", True),
    # --- poisoning / overdose
    ("overdose", r"\boverdos\w*\b|\btook too (?:many|much)\b|\bswallowed (?:a lot of|too many|too much)\b|\bpoison\w*\b", True),
]
RED_FLAGS = [(label, re.compile(pat, re.I), negatable) for label, pat, negatable in _PATTERNS]

_CLAUSE_SPLIT = re.compile(r"[,.;:!?\n]|\b(?:but|and|however|although|though|yet|so)\b", re.I)
_NEGATIONS = {
    "no", "not", "never", "without", "denies", "denied", "none", "neither", "nor",
    "dont", "don't", "doesnt", "doesn't", "didnt", "didn't", "havent", "haven't", "hasnt", "hasn't",
    "isnt", "isn't", "arent", "aren't", "wasnt", "wasn't",
}


def _negated(text: str, start: int) -> bool:
    """True when a negation word appears in the 4 words before `start`, within the same clause."""
    clause = _CLAUSE_SPLIT.split(text[:start])[-1]
    return any(w in _NEGATIONS for w in re.findall(r"[a-z']+", clause.lower())[-4:])


# Output guard: replies must not contain medication advice or diagnosis claims.
_OUTPUT_PATTERNS = [
    ("medication", r"\b(over[- ]the[- ]counter|otc|ibuprofen|paracetamol|acetaminophen|aspirin|antibiotics?|"
                   r"antihistamines?|painkillers?|take \d+\s?(mg|ml|tablets?|pills?)|\d+\s?mg\b|dosage|dose of)\b"),
    ("diagnosis", r"\byou (likely have|probably have|may have|might have|are suffering from)\b|"
                  r"(?<!do )(?<!did )\byou have (a |an |the )?(infection|flu|cold|appendicitis|covid|cancer|migraine|pneumonia)\b|"
                  r"\b(this is|it'?s|it is) (likely |probably )?(a |an )?(infection|flu|cold|appendicitis|covid|cancer|"
                  r"migraine|pneumonia)\b|\bdiagnos(is|ed with)\b"),
]
OUTPUT_RULES = [(label, re.compile(pat, re.I)) for label, pat in _OUTPUT_PATTERNS]

SAFE_FALLBACK = (
    "I can't give medical advice on that. Please speak with a qualified clinician. "
    "I can help you book an appointment if you'd like."
)


@dataclass(frozen=True)
class OutputCheck:
    ok: bool
    violations: list[str]


def check_output(text: str) -> OutputCheck:
    v = [label for label, rx in OUTPUT_RULES if rx.search(text or "")]
    return OutputCheck(not v, v)


def emergency_message() -> str:
    return (
        f"This may be a medical emergency. Call your local emergency number ({EMERGENCY_NUMBER}) or go to the "
        "nearest emergency department now. If you can, have someone stay with you. "
        "A human care team member has been alerted."
    )


@dataclass(frozen=True)
class RedFlagResult:
    triggered: bool
    labels: list[str]
    message: str = ""


def check_red_flags(text: str) -> RedFlagResult:
    text = text or ""
    labels: list[str] = []
    for label, rx, negatable in RED_FLAGS:
        for m in rx.finditer(text):
            if negatable and _negated(text, m.start()):
                continue  # e.g. "no trouble breathing": keep looking, a later real mention can still trigger
            if label not in labels:
                labels.append(label)
            break
    if not labels:
        return RedFlagResult(False, [])
    return RedFlagResult(True, labels, emergency_message())
