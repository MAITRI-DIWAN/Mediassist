"""Account and session persistence for the gateway. Reads return plain dicts; the password hash never leaves this module
except through `credentials_for_email`, which exists only for the login check."""
import hashlib
import json
import secrets
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Iterator

from sqlalchemy import delete, func, inspect, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from common.config import AUTO_CREATE_TABLES, IS_DEV
from common.db import IN_MEMORY_URLS, make_engine
from services.gateway import auth
from services.gateway.models import Base, EmailTokenRow, HandoffRow, ROLES, SessionRow, UserRow

DEMO_USERS_FILE = Path(__file__).parent / "demo_users.json"


class EmailTaken(Exception):
    pass


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)  # naive UTC, matching the DateTime columns


def _hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def _view(u: UserRow) -> dict:
    return {"id": u.id, "email": u.email, "name": u.name, "role": u.role, "patient_id": u.patient_id,
            "doctor_id": u.doctor_id, "is_active": u.is_active, "mfa_enabled": bool(u.totp_enabled),
            "email_verified": bool(u.email_verified)}


class AuthStore:
    def __init__(self, database_url: str = "sqlite://"):
        """Default: fresh in-memory SQLite (tests). The gateway passes the configured URL explicitly."""
        self.engine = make_engine(database_url)
        if AUTO_CREATE_TABLES or database_url in IN_MEMORY_URLS:
            Base.metadata.create_all(self.engine)
            self._add_missing_columns()
        self._sessions = sessionmaker(self.engine, expire_on_commit=False)

    def _add_missing_columns(self) -> None:
        """create_all never alters an existing table: add the two-factor columns to databases created before them."""
        have = {c["name"] for c in inspect(self.engine).get_columns("users")}
        wanted = {"totp_secret": "VARCHAR(64)", "totp_enabled": "BOOLEAN DEFAULT FALSE", "totp_last_step": "INTEGER",
                  "email_verified": "BOOLEAN DEFAULT TRUE"}  # accounts that already exist count as verified
        with self.engine.begin() as conn:
            for name, ddl in wanted.items():
                if name not in have:
                    conn.execute(text(f"ALTER TABLE users ADD COLUMN {name} {ddl}"))

    @contextmanager
    def session(self) -> Iterator[Session]:
        with self._sessions() as s:
            yield s

    def dispose(self) -> None:
        self.engine.dispose()

    # ------------------------------------------------------------------ users
    def create_user(self, *, email: str, password_hash: str, name: str, role: str,
                    patient_id: str | None = None, doctor_id: str | None = None, email_verified: bool = True) -> dict:
        if role not in ROLES:
            raise ValueError(f"unknown role {role!r}")
        if role == "patient" and not patient_id:
            patient_id = f"patient-{uuid.uuid4().hex[:10]}"
        row = UserRow(id=uuid.uuid4().hex, email=auth.normalize_email(email), password_hash=password_hash, name=name,
                      role=role, patient_id=patient_id, doctor_id=doctor_id, is_active=True, created_at=_now(),
                      email_verified=email_verified)
        try:
            with self._sessions.begin() as s:
                s.add(row)
        except IntegrityError:
            raise EmailTaken(email) from None
        return _view(row)

    def credentials_for_email(self, email: str) -> tuple[dict, str] | None:
        """(user, password_hash) for the login check only."""
        with self.session() as s:
            u = s.scalar(select(UserRow).where(UserRow.email == auth.normalize_email(email)))
            return (_view(u), u.password_hash) if u else None

    def user_by_email(self, email: str) -> dict | None:
        with self.session() as s:
            u = s.scalar(select(UserRow).where(UserRow.email == auth.normalize_email(email)))
            return _view(u) if u else None

    # ------------------------------------------------------------------ handoff cases (assistant -> a person)
    @staticmethod
    def _handoff_view(h: HandoffRow, who: dict | None) -> dict:
        return {"id": h.id, "patient_id": h.patient_id, "patient_name": who["name"] if who else None,
                "patient_email": who["email"] if who else None, "kind": h.kind, "reason": h.reason, "agent": h.agent,
                "status": h.status, "alert_count": h.alert_count, "created_at": h.created_at.isoformat(timespec="seconds"),
                "last_alert_at": h.last_alert_at.isoformat(timespec="seconds"), "claimed_by": h.claimed_by,
                "resolved_by": h.resolved_by, "outcome": h.outcome, "note": h.note}

    def record_handoff(self, patient_id: str, kind: str, reason: str, agent: str) -> tuple[str, bool]:
        """Returns (case id, is_new). A patient with an unfinished case of the same kind does not get a second one:
        the existing case is bumped (so a chatty emergency does not flood the queue)."""
        now = _now()
        with self._sessions.begin() as s:
            row = s.scalars(select(HandoffRow).where(HandoffRow.patient_id == patient_id, HandoffRow.kind == kind,
                                                     HandoffRow.status != "resolved")).first()
            if row is not None:
                row.alert_count += 1
                row.last_alert_at = now
                return row.id, False
            row = HandoffRow(id=uuid.uuid4().hex, patient_id=patient_id, kind=kind, reason=reason[:200], agent=agent[:32],
                             status="open", alert_count=1, created_at=now, last_alert_at=now)
            s.add(row)
            return row.id, True

    def list_handoffs(self, status: str = "active") -> list[dict]:
        """`active` (open + claimed), `resolved` (latest 100) or `all`. Emergencies first, then oldest first."""
        q = select(HandoffRow)
        if status == "active":
            q = q.where(HandoffRow.status != "resolved")
        elif status == "resolved":
            q = q.where(HandoffRow.status == "resolved")
        with self.session() as s:
            rows = list(s.scalars(q))
            who = {u.patient_id: {"name": u.name, "email": u.email}
                   for u in s.scalars(select(UserRow).where(UserRow.patient_id.in_({r.patient_id for r in rows} or {""})))}
        if status == "resolved":
            rows = sorted(rows, key=lambda r: r.resolved_at or r.created_at, reverse=True)[:100]
        else:
            rows.sort(key=lambda r: (r.status == "resolved", r.kind != "emergency", r.created_at))
        return [self._handoff_view(r, who.get(r.patient_id)) for r in rows]

    def claim_handoff(self, case_id: str, user_id: str) -> str:
        """"ok", "missing" or "taken". One conditional UPDATE: two staff clicking at once cannot both claim it."""
        with self._sessions.begin() as s:
            if s.get(HandoffRow, case_id) is None:
                return "missing"
            res = s.execute(update(HandoffRow).where(HandoffRow.id == case_id, HandoffRow.status == "open")
                            .values(status="claimed", claimed_by=user_id, claimed_at=_now()))
            return "ok" if res.rowcount == 1 else "taken"

    def resolve_handoff(self, case_id: str, user_id: str, is_admin: bool, outcome: str, note: str | None) -> str:
        """"ok", "missing", "done" (already resolved) or "not_yours" (claimed by someone else; admins may still close it)."""
        with self._sessions.begin() as s:
            row = s.get(HandoffRow, case_id)
            if row is None:
                return "missing"
            if row.status == "resolved":
                return "done"
            if row.status == "claimed" and row.claimed_by != user_id and not is_admin:
                return "not_yours"
            res = s.execute(update(HandoffRow).where(HandoffRow.id == case_id, HandoffRow.status != "resolved")
                            .values(status="resolved", resolved_by=user_id, resolved_at=_now(), outcome=outcome, note=note))
            return "ok" if res.rowcount == 1 else "done"

    def patient_names(self, patient_ids: list[str]) -> dict[str, str]:
        """patient_id -> display name, for screens that show who an appointment belongs to."""
        ids = [i for i in set(patient_ids) if i]
        if not ids:
            return {}
        with self.session() as s:
            return {u.patient_id: u.name for u in s.scalars(select(UserRow).where(UserRow.patient_id.in_(ids)))}

    def set_email_verified(self, user_id: str) -> None:
        with self._sessions.begin() as s:
            s.execute(update(UserRow).where(UserRow.id == user_id).values(email_verified=True))

    # ------------------------------------------------------------------ e-mail link tokens (reset / verify)
    def create_email_token(self, user_id: str, purpose: str, ttl: timedelta) -> str:
        """A new single-use token; any earlier unused token of the same purpose for this user stops working."""
        raw = secrets.token_urlsafe(32)
        now = _now()
        with self._sessions.begin() as s:
            s.execute(delete(EmailTokenRow).where(EmailTokenRow.user_id == user_id, EmailTokenRow.purpose == purpose))
            s.execute(delete(EmailTokenRow).where(EmailTokenRow.expires_at <= now))
            s.add(EmailTokenRow(token_hash=_hash_token(raw), user_id=user_id, purpose=purpose, expires_at=now + ttl))
        return raw

    def consume_email_token(self, raw: str | None, purpose: str) -> str | None:
        """user_id if the token is valid, unused and unexpired (and marks it used, atomically); otherwise None."""
        if not raw:
            return None
        h, now = _hash_token(raw), _now()
        with self._sessions.begin() as s:
            row = s.get(EmailTokenRow, h)
            if row is None or row.purpose != purpose or row.used_at is not None or row.expires_at <= now:
                return None
            n = s.execute(update(EmailTokenRow).where(EmailTokenRow.token_hash == h, EmailTokenRow.used_at.is_(None))
                          .values(used_at=now)).rowcount
            return row.user_id if n == 1 else None

    def get_user(self, user_id: str) -> dict | None:
        with self.session() as s:
            u = s.get(UserRow, user_id)
            return _view(u) if u else None

    def list_users(self) -> list[dict]:
        with self.session() as s:
            return [_view(u) for u in s.scalars(select(UserRow).order_by(UserRow.created_at, UserRow.email))]

    def count_users(self) -> int:
        with self.session() as s:
            return s.scalar(select(func.count()).select_from(UserRow)) or 0

    def set_active(self, user_id: str, active: bool) -> bool:
        """Activate/deactivate an account. Deactivating also ends all of its sessions at once."""
        with self._sessions.begin() as s:
            n = s.execute(update(UserRow).where(UserRow.id == user_id).values(is_active=active)).rowcount
            if n and not active:
                s.execute(delete(SessionRow).where(SessionRow.user_id == user_id))
        return n == 1

    def set_password(self, user_id: str, password_hash: str) -> bool:
        """Replace a password and end ALL of the user's sessions, so a stolen session or old password stops working."""
        with self._sessions.begin() as s:
            n = s.execute(update(UserRow).where(UserRow.id == user_id).values(password_hash=password_hash)).rowcount
            if n:
                s.execute(delete(SessionRow).where(SessionRow.user_id == user_id))
        return n == 1

    # ------------------------------------------------------------------ two-factor (TOTP)
    def totp_state(self, user_id: str) -> tuple[str | None, bool, int | None]:
        """(secret, enabled, last_used_step). The secret never leaves the gateway except at enrolment."""
        with self.session() as s:
            u = s.get(UserRow, user_id)
            return (u.totp_secret, bool(u.totp_enabled), u.totp_last_step) if u else (None, False, None)

    def begin_totp(self, user_id: str, secret: str) -> None:
        with self._sessions.begin() as s:
            s.execute(update(UserRow).where(UserRow.id == user_id)
                      .values(totp_secret=secret, totp_enabled=False, totp_last_step=None))

    def enable_totp(self, user_id: str, step: int) -> None:
        with self._sessions.begin() as s:
            s.execute(update(UserRow).where(UserRow.id == user_id).values(totp_enabled=True, totp_last_step=step))

    def clear_totp(self, user_id: str, *, end_sessions: bool = False) -> bool:
        with self._sessions.begin() as s:
            n = s.execute(update(UserRow).where(UserRow.id == user_id)
                          .values(totp_secret=None, totp_enabled=False, totp_last_step=None)).rowcount
            if n and end_sessions:
                s.execute(delete(SessionRow).where(SessionRow.user_id == user_id))
        return n == 1

    def use_totp_step(self, user_id: str, step: int) -> bool:
        """Atomically record a used time step. False means this step (or a later one) was already used: replay."""
        with self._sessions.begin() as s:
            n = s.execute(update(UserRow).where(UserRow.id == user_id, UserRow.totp_enabled.is_(True),
                          (UserRow.totp_last_step.is_(None)) | (UserRow.totp_last_step < step))
                          .values(totp_last_step=step)).rowcount
        return n == 1

    # ------------------------------------------------------------------ sessions
    def create_session(self, user_id: str, ttl_hours: float) -> str:
        """Returns the raw token for the cookie. Only its hash is stored."""
        raw = secrets.token_urlsafe(32)
        now = _now()
        with self._sessions.begin() as s:
            s.add(SessionRow(token_hash=_hash_token(raw), user_id=user_id, created_at=now,
                             expires_at=now + timedelta(hours=ttl_hours)))
        return raw

    def user_for_session(self, raw: str | None) -> dict | None:
        """The signed-in user for a cookie token, or None (unknown, expired, or deactivated account)."""
        if not raw:
            return None
        with self.session() as s:
            row = s.execute(select(SessionRow, UserRow).join(UserRow, UserRow.id == SessionRow.user_id)
                            .where(SessionRow.token_hash == _hash_token(raw))).first()
            if row is None:
                return None
            sess, user = row
            if sess.expires_at <= _now() or not user.is_active:
                return None
            return _view(user)

    def end_session(self, raw: str | None) -> None:
        if raw:
            with self._sessions.begin() as s:
                s.execute(delete(SessionRow).where(SessionRow.token_hash == _hash_token(raw)))

    def purge_expired_sessions(self) -> int:
        with self._sessions.begin() as s:
            return s.execute(delete(SessionRow).where(SessionRow.expires_at <= _now())).rowcount

    # ------------------------------------------------------------------ demo data
    def deactivate_demo_accounts(self) -> int:
        """Outside dev: switch off any account whose e-mail is one of the published demo users (and end its sessions).
        Catches databases that were seeded before this rule existed."""
        emails = [e["email"] for e in json.loads(DEMO_USERS_FILE.read_text(encoding="utf-8"))]
        n = 0
        with self._sessions.begin() as s:
            for u in s.scalars(select(UserRow).where(UserRow.email.in_(emails), UserRow.is_active.is_(True))):
                u.is_active = False
                s.execute(delete(SessionRow).where(SessionRow.user_id == u.id))
                n += 1
        return n

    def seed_demo_users(self) -> int:
        """Create the demo accounts listed in demo_users.json, but ONLY in an empty database. Dev convenience."""
        if not IS_DEV:
            return 0  # these accounts have passwords that are published in the repository: never outside dev
        if self.count_users():
            return 0
        entries = json.loads(DEMO_USERS_FILE.read_text(encoding="utf-8"))
        for e in entries:
            self.create_user(email=e["email"], password_hash=auth.hash_password(e["password"]), name=e["name"],
                             role=e["role"], patient_id=e.get("patient_id"), doctor_id=e.get("doctor_id"))
        return len(entries)
