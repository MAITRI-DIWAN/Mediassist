"""Password hashing, password/e-mail rules, and login rate limiting. No HTTP, no database."""
import base64
import hashlib
import hmac
import os
import re
import struct
import time
from collections import defaultdict, deque

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# argon2id with the library's recommended defaults.
_hasher = PasswordHasher()
_DUMMY_HASH = _hasher.hash("dummy password used only to equalise timing")


def use_cheap_hashing() -> None:
    """TEST ONLY: minimal argon2 cost so test suites stay fast. Never call this outside tests."""
    global _hasher, _DUMMY_HASH
    _hasher = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)
    _DUMMY_HASH = _hasher.hash("dummy password used only to equalise timing")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        return _hasher.verify(stored_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def burn_time(password: str) -> None:
    """Spend the same time as a real check, so response time does not reveal whether an e-mail has an account."""
    verify_password(password, _DUMMY_HASH)


_EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
_COMMON = {
    "password123", "1234567890", "qwertyuiop", "password1234", "letmein1234", "iloveyou123", "password12345",
    "1234567890a", "123456789a", "a123456789", "qwerty12345", "qwertyuiop1", "1qaz2wsx3edc", "welcome1234",
    "admin12345", "administrator1", "changeme123", "passw0rd123", "p@ssw0rd123", "abc1234567", "mediassist1",
    "mediassist123", "hospital123", "doctor12345", "patient12345",
}


def normalize_email(email: str) -> str:
    return email.strip().lower()


def email_problem(email: str) -> str | None:
    return None if _EMAIL.match(email) and len(email) <= 254 else "Enter a valid e-mail address."


def password_problem(password: str) -> str | None:
    """Human-readable reason a password is unacceptable, or None."""
    if len(password) < 10:
        return "Password must be at least 10 characters."
    if len(password) > 128:
        return "Password must be at most 128 characters."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Password must contain at least one letter and one digit."
    if password.lower() in _COMMON or len(set(password)) < 4:
        return "That password is too common."
    return None


# ---------------------------------------------------------------- TOTP (RFC 6238, authenticator apps)
TOTP_STEP = 30


def new_totp_secret() -> str:
    return base64.b32encode(os.urandom(20)).decode().rstrip("=")


def _totp_code(secret: str, step: int) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    o = digest[-1] & 0x0F
    return f"{(struct.unpack('>I', digest[o:o + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"


def verify_totp(secret: str, code: str, last_step: int | None = None, now: float | None = None) -> int | None:
    """The time step the code belongs to (accepting one step of clock drift either way), or None. A step at or before
    `last_step` is refused, so a code that was already used cannot be used again."""
    code = (code or "").strip().replace(" ", "")
    if not (len(code) == 6 and code.isdigit()):
        return None
    current = int((time.time() if now is None else now) // TOTP_STEP)
    for step in (current, current - 1, current + 1):
        if hmac.compare_digest(_totp_code(secret, step), code) and (last_step is None or step > last_step):
            return step
    return None


def otpauth_uri(secret: str, email: str, issuer: str = "MediAssist") -> str:
    from urllib.parse import quote

    return f"otpauth://totp/{quote(issuer)}:{quote(email)}?secret={secret}&issuer={quote(issuer)}&digits=6&period={TOTP_STEP}"


class RateLimiter:
    """Sliding-window limiter (in memory: one process). `allowed(key)` -> (ok, retry_after_seconds)."""

    def __init__(self, max_attempts: int, window_seconds: int, clock=time.monotonic):
        self.max, self.window, self._clock = max_attempts, window_seconds, clock
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str) -> deque[float]:
        now = self._clock()
        if len(self._hits) > 10_000:  # evict idle keys so unique keys from an attacker cannot grow memory forever
            for k in [k for k, v in self._hits.items() if not v or now - v[-1] >= self.window]:
                del self._hits[k]
        q = self._hits.get(key)
        if q is None:
            return deque()  # a lookup alone must not create an entry
        while q and now - q[0] >= self.window:
            q.popleft()
        if not q:
            del self._hits[key]
            return deque()
        return q

    def allowed(self, key: str) -> tuple[bool, int]:
        q = self._prune(key)
        if len(q) < self.max:
            return True, 0
        return False, max(1, int(self.window - (self._clock() - q[0])) + 1)

    def record_failure(self, key: str) -> None:
        self._prune(key)
        self._hits[key].append(self._clock())

    def reset(self, key: str) -> None:
        self._hits.pop(key, None)
