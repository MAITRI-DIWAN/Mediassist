"""Shared configuration. Every service reads its settings from environment variables (and an optional .env)."""
import os
from pathlib import Path


def _load_dotenv() -> None:
    """Minimal .env loader (no dependency). Real environment variables win."""
    p = Path(__file__).resolve().parents[1] / ".env"
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()

# MEDIASSIST_ENV: "dev" only for local work. Anything else (including unset) is treated as production, so the safe
# behaviour is the default and insecure conveniences must be asked for.
ENV = os.getenv("MEDIASSIST_ENV", "production").lower()
IS_DEV = ENV == "dev"

# --- service topology -------------------------------------------------------
GATEWAY_PORT = int(os.getenv("GATEWAY_PORT", "8000"))
AGENT_PORT = int(os.getenv("AGENT_PORT", "8001"))
APPOINTMENTS_PORT = int(os.getenv("APPOINTMENTS_PORT", "8002"))
RECORDS_PORT = int(os.getenv("RECORDS_PORT", "8003"))
BILLING_PORT = int(os.getenv("BILLING_PORT", "8004"))
AGENT_URL = os.getenv("AGENT_URL", f"http://localhost:{AGENT_PORT}")
APPOINTMENTS_URL = os.getenv("APPOINTMENTS_URL", f"http://localhost:{APPOINTMENTS_PORT}")
RECORDS_URL = os.getenv("RECORDS_URL", f"http://localhost:{RECORDS_PORT}")
BILLING_URL = os.getenv("BILLING_URL", f"http://localhost:{BILLING_PORT}")

# Shared secret between internal callers (gateway, agent) and downstream services.
# Services are not meant to be reachable by the public; this is defence in depth. Set a real value outside dev.
# Outside dev there is NO default: a missing, short or well-known token stops the service at startup.
_DEV_TOKEN = "dev-internal-token"
INTERNAL_TOKEN = os.getenv("INTERNAL_TOKEN", _DEV_TOKEN if IS_DEV else "")
if not IS_DEV and (len(INTERNAL_TOKEN) < 32 or INTERNAL_TOKEN == _DEV_TOKEN):
    raise RuntimeError("INTERNAL_TOKEN must be set to a random secret of at least 32 characters "
                       "(for example: python -c \"import secrets; print(secrets.token_urlsafe(48))\").")

# Per-hop timeouts (seconds). The agent hop is long because it waits on an LLM.
APPOINTMENTS_TIMEOUT = float(os.getenv("APPOINTMENTS_TIMEOUT", "5"))
RECORDS_TIMEOUT = float(os.getenv("RECORDS_TIMEOUT", "5"))
BILLING_TIMEOUT = float(os.getenv("BILLING_TIMEOUT", "5"))
AGENT_TIMEOUT = float(os.getenv("AGENT_TIMEOUT", "170"))

# Who creates the tables. Dev: the services do (zero setup). Otherwise the database is managed with Alembic migrations:
#   alembic -n gateway upgrade head   and   alembic -n appointments upgrade head   (see migrations/)
AUTO_CREATE_TABLES = os.getenv("AUTO_CREATE_TABLES", "true" if IS_DEV else "false").lower() == "true"

# --- Appointments database ---------------------------------------------------
# PostgreSQL (production):  postgresql+psycopg://USER:PASSWORD@localhost:5432/mediassist
# Default: a SQLite file in .data/ so the project runs with zero setup. Keep real credentials in .env only.
_ROOT = Path(__file__).resolve().parents[1]
APPOINTMENTS_DATABASE_URL = os.getenv("APPOINTMENTS_DATABASE_URL", f"sqlite:///{(_ROOT / '.data' / 'appointments.db').as_posix()}")

# --- Records and billing databases (each service owns its data; SQLite files by default, PostgreSQL supported) ---
RECORDS_DATABASE_URL = os.getenv("RECORDS_DATABASE_URL", f"sqlite:///{(_ROOT / '.data' / 'records.db').as_posix()}")
BILLING_DATABASE_URL = os.getenv("BILLING_DATABASE_URL", f"sqlite:///{(_ROOT / '.data' / 'billing.db').as_posix()}")

# --- Gateway: accounts and sessions -------------------------------------------
# The gateway owns user accounts. Default: SQLite file in .data/. For PostgreSQL set GATEWAY_DATABASE_URL.
GATEWAY_DATABASE_URL = os.getenv("GATEWAY_DATABASE_URL", f"sqlite:///{(_ROOT / '.data' / 'gateway.db').as_posix()}")
SESSION_TTL_HOURS = float(os.getenv("SESSION_TTL_HOURS", "12"))
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false" if IS_DEV else "true").lower() == "true"  # Secure cookie unless dev
# Peers allowed to tell us the real client address via X-Forwarded-For (your reverse proxy / the Next.js server).
TRUSTED_PROXIES = tuple(p.strip() for p in os.getenv("TRUSTED_PROXIES", "127.0.0.1,::1").split(",") if p.strip())
# Where audit events are written. Empty = stderr. Point this at a file that is shipped to central, access-controlled storage.
# Per-account caps on AI chat messages (the model is billed per call). Raise only with a spending alert in place.
CHAT_PER_MINUTE = int(os.getenv("CHAT_PER_MINUTE", "12"))
CHAT_PER_DAY = int(os.getenv("CHAT_PER_DAY", "300"))
AUDIT_LOG_FILE = os.getenv("AUDIT_LOG_FILE", "")
# Demo accounts exist for local development only. Outside dev they are never created, whatever this says.
SEED_DEMO_USERS = IS_DEV and os.getenv("SEED_DEMO_USERS", "true").lower() == "true"
# --- e-mail (password reset, e-mail verification) ----------------------------
SMTP_HOST = os.getenv("SMTP_HOST", "")            # empty = console backend (dev only)
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_STARTTLS = os.getenv("SMTP_STARTTLS", "true").lower() == "true"
MAIL_FROM = os.getenv("MAIL_FROM", "MediAssist <no-reply@mediassist.test>")
# Where to e-mail a heads-up when the assistant hands an EMERGENCY to a person (a shared mailbox the front desk watches).
HANDOFF_ALERT_EMAIL = os.getenv("HANDOFF_ALERT_EMAIL", "")
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000").rstrip("/")   # base of links placed in e-mails
# New patients must confirm their e-mail before they can sign in. Registration then answers the same way whether or not
# the address is already registered (no account enumeration). Off in dev so local sign-up stays one step.
EMAIL_VERIFICATION = os.getenv("EMAIL_VERIFICATION", "false" if IS_DEV else "true").lower() == "true"
RESET_TOKEN_MINUTES = int(os.getenv("RESET_TOKEN_MINUTES", "30"))
VERIFY_TOKEN_HOURS = int(os.getenv("VERIFY_TOKEN_HOURS", "48"))

# Two-factor sign-in: staff roles must enrol (TOTP authenticator app) before they can use privileged endpoints.
MFA_ENFORCED = os.getenv("MFA_ENFORCED", "false" if IS_DEV else "true").lower() == "true"
MFA_ROLES = tuple(r.strip() for r in os.getenv("MFA_ROLES", "admin,staff,doctor").split(",") if r.strip())
# Where login/chat counters live. "memory" is per process (fine for one dev server); "db" shares them across workers.
RATE_LIMIT_BACKEND = os.getenv("RATE_LIMIT_BACKEND", "memory" if IS_DEV else "db").lower()
LOGIN_MAX_ATTEMPTS = int(os.getenv("LOGIN_MAX_ATTEMPTS", "5"))
LOGIN_WINDOW_SECONDS = int(os.getenv("LOGIN_WINDOW_SECONDS", "300"))

# --- LLM (agent service) ----------------------------------------------------
PROVIDER = os.getenv("MEDIASSIST_PROVIDER", "ollama")  # "ollama" | "gemini"
OLLAMA_HOST = os.getenv("OLLAMA_HOST_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
# Outside dev the Gemini provider refuses to start unless this is "true": a person must confirm the vendor agreement
# (data processing terms, no training on the data, retention, region) covers patient text.
EXTERNAL_LLM_APPROVED = os.getenv("EXTERNAL_LLM_APPROVED", "false").lower() == "true"
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

# --- product ----------------------------------------------------------------
EMERGENCY_NUMBER = os.getenv("EMERGENCY_NUMBER", "112")
