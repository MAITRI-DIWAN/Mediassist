"""Gateway database: user accounts and login sessions (SQLAlchemy; PostgreSQL or SQLite)."""
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

ROLES = ("patient", "doctor", "staff", "admin")


class Base(DeclarativeBase):
    pass


class UserRow(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)  # stored lower-case
    password_hash: Mapped[str] = mapped_column(String(255))                   # argon2id; the password is never stored
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(16))
    patient_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)  # id used by other services
    doctor_id: Mapped[str | None] = mapped_column(String(32), nullable=True)                # links a doctor account
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    # Two-factor (TOTP). The secret is pending until totp_enabled; totp_last_step blocks replay of a used code.
    totp_secret: Mapped[str | None] = mapped_column(String(64), nullable=True)
    totp_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    totp_last_step: Mapped[int | None] = mapped_column(Integer, nullable=True)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=True)  # False only for self-registered, unconfirmed

    __table_args__ = (CheckConstraint(f"role IN {ROLES}", name="ck_users_role"),)


class EmailTokenRow(Base):
    """Single-use link token for password reset or e-mail verification. Only the SHA-256 is stored."""

    __tablename__ = "email_tokens"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(16))   # "reset" | "verify"
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


HANDOFF_KINDS = ("emergency", "clinical", "technical", "other")
HANDOFF_STATUSES = ("open", "claimed", "resolved")


class HandoffRow(Base):
    """A conversation the assistant passed to a person. Holds NO message text: only who, what kind and a fixed reason label,
    so staff know whom to contact and how urgent it is. Repeat alerts from the same patient fold into one case."""

    __tablename__ = "handoff_cases"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(64), index=True)
    kind: Mapped[str] = mapped_column(String(12))
    reason: Mapped[str] = mapped_column(String(200))
    agent: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(10), default="open", index=True)
    alert_count: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    last_alert_at: Mapped[datetime] = mapped_column(DateTime)
    claimed_by: Mapped[str | None] = mapped_column(String(32), nullable=True)
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    resolved_by: Mapped[str | None] = mapped_column(String(32), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    outcome: Mapped[str | None] = mapped_column(String(32), nullable=True)
    note: Mapped[str | None] = mapped_column(String(300), nullable=True)

    __table_args__ = (
        CheckConstraint(f"kind IN {HANDOFF_KINDS}", name="ck_handoff_kind"),
        CheckConstraint(f"status IN {HANDOFF_STATUSES}", name="ck_handoff_status"),
    )


class RateHitRow(Base):
    """One counted attempt, for rate limits shared by every worker process (see limiter_db.py)."""

    __tablename__ = "rate_hits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bucket: Mapped[str] = mapped_column(String(32), index=True)
    key: Mapped[str] = mapped_column(String(320), index=True)
    at: Mapped[float] = mapped_column(Float, index=True)


class SessionRow(Base):
    """Server-side login session. The cookie holds a random token; only its SHA-256 is stored, so a leaked database
    cannot be used to hijack sessions, and deleting a row logs that device out immediately."""

    __tablename__ = "sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
