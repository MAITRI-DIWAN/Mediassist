"""Conversation sessions. One turn function shared by the API, CLI and evals."""
import time
import uuid
from dataclasses import dataclass, field

from services.agent.core.state import AgentResult, AgentState

MAX_HISTORY = 20
CONTEXT_TURNS = 10


@dataclass
class Session:
    patient_id: str
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    history: list[dict] = field(default_factory=list)
    pending: dict | None = None
    last_agent: str | None = None
    touched: float = field(default_factory=time.time)


class SessionStore:
    def __init__(self, ttl: float = 3600, max_sessions: int = 5000):
        self._s: dict[str, Session] = {}
        self.ttl, self.max = ttl, max_sessions

    def create(self, patient_id: str) -> Session:
        self._prune()
        sess = Session(patient_id=patient_id)
        self._s[sess.id] = sess
        return sess

    def get(self, session_id: str | None) -> Session | None:
        sess = self._s.get(session_id or "")
        if sess and time.time() - sess.touched > self.ttl:
            del self._s[sess.id]
            return None
        return sess

    def _prune(self) -> None:
        now = time.time()
        for k in [k for k, v in self._s.items() if now - v.touched > self.ttl]:
            del self._s[k]
        while len(self._s) >= self.max:  # drop oldest
            del self._s[min(self._s, key=lambda k: self._s[k].touched)]


def chat_turn(bot, sess: Session, message: str) -> AgentResult:
    state = AgentState(
        patient_id=sess.patient_id,
        user_message=message,
        history=sess.history[-CONTEXT_TURNS:],
        pending=sess.pending,
        last_agent=sess.last_agent,
    )
    res = bot.run(state)
    sess.history += [{"role": "user", "text": message}, {"role": "assistant", "text": res.reply}]
    sess.history = sess.history[-MAX_HISTORY:]
    sess.pending = res.pending
    sess.last_agent = res.agent
    sess.touched = time.time()
    return res
