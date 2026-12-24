"""Authentication and account endpoints, handled by the gateway itself (not forwarded)."""
import ipaddress
from datetime import timedelta
from typing import Callable

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from common import mailer
from common.audit import audit
from common.config import COOKIE_SECURE, LOGIN_MAX_ATTEMPTS, LOGIN_WINDOW_SECONDS, SESSION_TTL_HOURS, TRUSTED_PROXIES
from common.config import (
    CHAT_PER_DAY, CHAT_PER_MINUTE, EMAIL_VERIFICATION, FRONTEND_URL, RESET_TOKEN_MINUTES, VERIFY_TOKEN_HOURS, MFA_ENFORCED, MFA_ROLES, RATE_LIMIT_BACKEND,
)
from services.gateway.limiter_db import DbRateLimiter
from services.gateway import auth
from services.gateway.store import AuthStore, EmailTaken

COOKIE_NAME = "mediassist_session"
CSRF_HEADER = "x-requested-by"      # browsers cannot add a custom header to a cross-site form post or image request
CSRF_VALUE = "mediassist"
MFA_PROMPT = "Enter the 6-digit code from your authenticator app."   # the web form shows a code box when it sees this
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def csrf_ok(request: Request) -> bool:
    return request.method in SAFE_METHODS or request.headers.get(CSRF_HEADER) == CSRF_VALUE


def csrf_guard(request: Request) -> None:
    if not csrf_ok(request):
        raise HTTPException(403, "Missing or invalid request header.")


def make_limiters(engine_getter=None) -> dict:
    """Counters for sign-in, sign-up and chat. With RATE_LIMIT_BACKEND=db (the default outside dev) they live in the
    gateway database so every worker process and replica shares them; otherwise they are per process."""
    def make(name: str, attempts: int, window: int):
        if RATE_LIMIT_BACKEND == "db" and engine_getter is not None:
            return DbRateLimiter(name, attempts, window, engine_getter)
        return auth.RateLimiter(attempts, window)

    return {
        "login_account": make("login_account", LOGIN_MAX_ATTEMPTS, LOGIN_WINDOW_SECONDS),   # per (ip, e-mail)
        "login_ip": make("login_ip", LOGIN_MAX_ATTEMPTS * 4, LOGIN_WINDOW_SECONDS),         # per ip, across e-mails
        "login_email": make("login_email", LOGIN_MAX_ATTEMPTS * 4, LOGIN_WINDOW_SECONDS),   # per e-mail, across ips
        "register": make("register", 10, 3600),
        "chat_minute": make("chat_minute", CHAT_PER_MINUTE, 60),                            # per signed-in account
        "chat_day": make("chat_day", CHAT_PER_DAY, 86400),
        "forgot_ip": make("forgot_ip", 10, 3600),        # reset / verification mails per ip
        "forgot_email": make("forgot_email", 3, 3600),   # ... and per address (stops mail-bombing someone)
    }


def store_of(request: Request) -> AuthStore:
    return request.app.state.auth_store


def current_user(request: Request) -> dict | None:
    """The signed-in user for this request's session cookie, or None. The ONLY place identity is decided."""
    return store_of(request).user_for_session(request.cookies.get(COOKIE_NAME))


def require_role(*roles: str, allow_unenrolled: bool = False) -> Callable[[Request], dict]:
    """`allow_unenrolled`: also let staff who have not set up two-factor yet through (only the endpoints they need to
    enrol, see who they are, change their password or sign out)."""
    def dependency(request: Request) -> dict:
        user = current_user(request)
        if user is None:
            raise HTTPException(401, "Please sign in to continue.")
        if roles and user["role"] not in roles:
            raise HTTPException(403, "You do not have access to this.")
        if MFA_ENFORCED and not allow_unenrolled and user["role"] in MFA_ROLES and not user["mfa_enabled"]:
            raise HTTPException(403, "Set up two-factor authentication first (POST /auth/mfa/setup).")
        return user
    return dependency


def public_user(u: dict) -> dict:
    return {k: u[k] for k in ("id", "email", "name", "role", "patient_id", "doctor_id", "mfa_enabled")}


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(COOKIE_NAME, token, max_age=int(SESSION_TTL_HOURS * 3600), httponly=True,
                        secure=COOKIE_SECURE, samesite="lax", path="/")


def _clear_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, secure=COOKIE_SECURE, samesite="lax")


def _trusted_proxy(address: str) -> bool:
    """Is this address one of our own proxies? TRUSTED_PROXIES entries may be single addresses or CIDR ranges."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    for entry in TRUSTED_PROXIES:
        try:
            if ip in ipaddress.ip_network(entry, strict=False):
                return True
        except ValueError:
            continue
    return False


def _client_ip(request: Request) -> str:
    """The real client address. X-Forwarded-For is believed only when the direct peer is one of our own proxies
    (TRUSTED_PROXIES); we walk it from the right and take the first hop that is not a proxy, so a client cannot
    choose its own address by sending the header."""
    peer = request.client.host if request.client else "unknown"
    if not _trusted_proxy(peer):
        return peer
    hops = [h.strip() for h in request.headers.get("x-forwarded-for", "").split(",") if h.strip()]
    for hop in reversed(hops):
        if not _trusted_proxy(hop):
            return hop
    return peer


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(max_length=254)
    password: str = Field(max_length=256)


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=256)
    code: str | None = Field(default=None, max_length=12)   # authenticator code, for accounts with two-factor on


class MfaCodeIn(BaseModel):
    code: str = Field(max_length=12)


class MfaDisableIn(BaseModel):
    password: str = Field(max_length=256)
    code: str = Field(max_length=12)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(max_length=256)
    new_password: str = Field(max_length=256)


class ResetPasswordIn(BaseModel):
    new_password: str = Field(max_length=256)


class CreateUserIn(RegisterIn):
    role: str = Field(pattern="^(doctor|staff|admin)$")
    doctor_id: str | None = Field(default=None, max_length=32)


router = APIRouter(dependencies=[Depends(csrf_guard)])


def _check_credentials_rules(email: str, password: str) -> None:
    problem = auth.email_problem(email) or auth.password_problem(password)
    if problem:
        raise HTTPException(400, problem)  # 400 (not 422) so the specific message reaches the person


def _throttle(request: Request, name: str, key: str, message: str) -> None:
    """Count one attempt against a named limiter and refuse (429) when it is over its limit. No-op if not configured."""
    limiter = request.app.state.limiters.get(name)
    if limiter is None:
        return
    ok, retry = limiter.allowed(key)
    if not ok:
        raise HTTPException(429, f"{message} Try again in {retry} seconds.", headers={"Retry-After": str(retry)})
    limiter.record_failure(key)


def _link(path: str, token: str) -> str:
    return f"{FRONTEND_URL}/{path}?token={token}"


def _send_verification(store: AuthStore, user: dict) -> None:
    token = store.create_email_token(user["id"], "verify", timedelta(hours=VERIFY_TOKEN_HOURS))
    mailer.send_mail(user["email"], "Confirm your MediAssist e-mail address",
                     f"Hello {user['name']},\n\nPlease confirm your e-mail address to finish creating your account:\n"
                     f"{_link('verify-email', token)}\n\nThe link works once and expires in {VERIFY_TOKEN_HOURS} hours. "
                     "If you did not sign up, ignore this message.\n")


@router.post("/auth/register", status_code=201)
def register(body: RegisterIn, request: Request, response: Response, background: BackgroundTasks):
    """Self-service sign-up. Always creates a PATIENT account; staff roles are created only by an admin.

    With EMAIL_VERIFICATION on, the answer is the same (202) whether or not the address is already registered, and the
    person signs in only after following the link we e-mail. That is what stops this form revealing who has an account."""
    ip = _client_ip(request)
    _throttle(request, "register", ip, "Too many sign-ups from here.")
    email = auth.normalize_email(body.email)
    _check_credentials_rules(email, body.password)
    store = store_of(request)
    password_hash = auth.hash_password(body.password)   # always computed: same work and time for a new or a taken address
    try:
        user = store.create_user(email=email, password_hash=password_hash, name=body.name.strip(), role="patient",
                                 email_verified=not EMAIL_VERIFICATION)
    except EmailTaken:
        if not EMAIL_VERIFICATION:
            raise HTTPException(409, "An account with this e-mail already exists. Try signing in.") from None
        background.add_task(mailer.send_mail, email, "Someone tried to create a MediAssist account with your address",
                            "Someone (hopefully you) tried to sign up with this e-mail address, but an account already "
                            f"exists.\nYou can sign in, or reset your password at {FRONTEND_URL}/forgot-password.\n")
        audit("auth.register_duplicate", service="gateway", ip=ip, text=email)
        response.status_code = 202
        return {"status": "verification_sent"}
    audit("auth.registered", service="gateway", user_id=user["id"], role="patient", ip=ip)
    if EMAIL_VERIFICATION:
        background.add_task(_send_verification, store, user)
        response.status_code = 202
        return {"status": "verification_sent"}
    _set_cookie(response, store.create_session(user["id"], SESSION_TTL_HOURS))
    return public_user(user)


class TokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class EmailIn(BaseModel):
    email: str = Field(max_length=254)


class NewPasswordIn(TokenIn):
    new_password: str = Field(max_length=256)


@router.post("/auth/verify-email")
def verify_email(body: TokenIn, request: Request):
    store = store_of(request)
    user_id = store.consume_email_token(body.token, "verify")
    if user_id is None:
        raise HTTPException(400, "This link is invalid or has expired. Request a new one from the sign-in page.")
    store.set_email_verified(user_id)
    audit("auth.email_verified", service="gateway", user_id=user_id, ip=_client_ip(request))
    return {"status": "verified"}


@router.post("/auth/resend-verification", status_code=202)
def resend_verification(body: EmailIn, request: Request, background: BackgroundTasks):
    """Always the same answer, so it cannot be used to find out who has an account."""
    ip = _client_ip(request)
    _throttle(request, "forgot_ip", ip, "Too many requests from here.")
    email = auth.normalize_email(body.email)
    _throttle(request, "forgot_email", email, "Too many requests for this address.")
    store = store_of(request)
    user = store.user_by_email(email)
    if user and user["is_active"] and not user["email_verified"]:
        background.add_task(_send_verification, store, user)
    return {"status": "sent_if_account_exists"}


@router.post("/auth/forgot-password", status_code=202)
def forgot_password(body: EmailIn, request: Request, background: BackgroundTasks):
    """Sends a reset link when the address has an active account. The answer is identical either way."""
    ip = _client_ip(request)
    _throttle(request, "forgot_ip", ip, "Too many requests from here.")
    email = auth.normalize_email(body.email)
    _throttle(request, "forgot_email", email, "Too many requests for this address.")
    store = store_of(request)
    user = store.user_by_email(email)
    if user and user["is_active"]:
        def send() -> None:
            token = store.create_email_token(user["id"], "reset", timedelta(minutes=RESET_TOKEN_MINUTES))
            mailer.send_mail(email, "Reset your MediAssist password",
                             f"Hello {user['name']},\n\nUse this link to choose a new password:\n"
                             f"{_link('reset-password', token)}\n\nIt works once and expires in {RESET_TOKEN_MINUTES} "
                             "minutes. If you did not ask for this, ignore this message: your password is unchanged.\n")
        background.add_task(send)
        audit("auth.reset_requested", service="gateway", user_id=user["id"], ip=ip)
    return {"status": "sent_if_account_exists"}


@router.post("/auth/reset-password")
def reset_password_with_token(body: NewPasswordIn, request: Request):
    """Finish a reset. Ends every session of the account. Two-factor (if on) still applies at the next sign-in."""
    _throttle(request, "forgot_ip", f"use|{_client_ip(request)}", "Too many attempts.")
    problem = auth.password_problem(body.new_password)
    if problem:
        raise HTTPException(400, problem)
    store = store_of(request)
    user_id = store.consume_email_token(body.token, "reset")
    if user_id is None:
        raise HTTPException(400, "This link is invalid or has expired. Request a new one.")
    store.set_password(user_id, auth.hash_password(body.new_password))
    store.set_email_verified(user_id)   # they just proved they control the inbox
    audit("auth.password_reset_by_link", service="gateway", user_id=user_id, ip=_client_ip(request))
    return {"status": "password_changed"}


@router.post("/auth/login")
def login(body: LoginIn, request: Request, response: Response):
    limiters = request.app.state.limiters
    email = auth.normalize_email(body.email)
    ip = _client_ip(request)
    account_key = f"{ip}|{email}"
    for name, key in (("login_account", account_key), ("login_ip", ip), ("login_email", email)):
        if name not in limiters:
            continue
        ok, retry = limiters[name].allowed(key)
        if not ok:
            audit("auth.login_throttled", service="gateway", ip=ip, text=email, limiter=name)
            raise HTTPException(429, f"Too many attempts. Try again in {retry} seconds.", headers={"Retry-After": str(retry)})

    store = store_of(request)
    found = store.credentials_for_email(email)
    if found is None:
        auth.burn_time(body.password)  # same work as a real check: timing must not reveal which e-mails exist
        valid = False
    else:
        user, stored_hash = found
        valid = auth.verify_password(body.password, stored_hash) and user["is_active"]
    if not valid:
        limiters["login_account"].record_failure(account_key)
        limiters["login_ip"].record_failure(ip)
        if "login_email" in limiters:
            limiters["login_email"].record_failure(email)
        audit("auth.login_failed", service="gateway", ip=ip, text=email)  # e-mail stored as a hash only
        raise HTTPException(401, "Incorrect e-mail or password.")  # identical for unknown e-mail, wrong password, inactive

    if not user["email_verified"]:
        raise HTTPException(403, "Please confirm your e-mail address first. We sent you a link when you signed up.")
    if user["mfa_enabled"]:
        secret, _, last_step = store.totp_state(user["id"])
        if not body.code:
            raise HTTPException(401, MFA_PROMPT)  # password was right: ask for the code (not counted as a failure)
        step = auth.verify_totp(secret or "", body.code, last_step)
        if step is None or not store.use_totp_step(user["id"], step):
            limiters["login_account"].record_failure(account_key)
            limiters["login_ip"].record_failure(ip)
            if "login_email" in limiters:
                limiters["login_email"].record_failure(email)
            audit("auth.mfa_failed", service="gateway", user_id=user["id"], ip=ip)
            raise HTTPException(401, "Incorrect authentication code.")

    limiters["login_account"].reset(account_key)
    store.end_session(request.cookies.get(COOKIE_NAME))  # never reuse an old session id after signing in
    _set_cookie(response, store.create_session(user["id"], SESSION_TTL_HOURS))
    audit("auth.login_ok", service="gateway", user_id=user["id"], role=user["role"], ip=ip)
    return public_user(user)


@router.post("/auth/logout")
def logout(request: Request, response: Response):
    u = current_user(request)
    if u:
        audit("auth.logout", service="gateway", user_id=u["id"], role=u["role"], ip=_client_ip(request))
    store_of(request).end_session(request.cookies.get(COOKIE_NAME))  # revoked on the server, not just forgotten by the browser
    _clear_cookie(response)
    return {"status": "signed_out"}


@router.post("/auth/change-password")
def change_password(body: ChangePasswordIn, request: Request, response: Response,
                    user: dict = Depends(require_role(allow_unenrolled=True))):
    """Signed-in user changes their own password. Re-checks the current one, ends every session (all devices), and
    signs this device in again with a fresh session."""
    key = f"pw|{user['id']}"
    ok, retry = request.app.state.limiters["login_account"].allowed(key)
    if not ok:
        raise HTTPException(429, f"Too many attempts. Try again in {retry} seconds.", headers={"Retry-After": str(retry)})
    store = store_of(request)
    found = store.credentials_for_email(user["email"])
    if found is None or not auth.verify_password(body.current_password, found[1]):
        request.app.state.limiters["login_account"].record_failure(key)
        audit("auth.password_change_failed", service="gateway", user_id=user["id"], ip=_client_ip(request))
        raise HTTPException(400, "Your current password is incorrect.")
    problem = auth.password_problem(body.new_password)
    if problem:
        raise HTTPException(400, problem)
    if body.new_password == body.current_password:
        raise HTTPException(400, "Choose a password different from the current one.")
    store.set_password(user["id"], auth.hash_password(body.new_password))
    _set_cookie(response, store.create_session(user["id"], SESSION_TTL_HOURS))
    audit("auth.password_changed", service="gateway", user_id=user["id"], role=user["role"], ip=_client_ip(request))
    return {"status": "password_changed"}


@router.post("/auth/mfa/setup")
def mfa_setup(request: Request, user: dict = Depends(require_role(allow_unenrolled=True))):
    """Start two-factor enrolment: returns the secret and an otpauth:// link for an authenticator app. Nothing changes
    for sign-in until the first code is confirmed at /auth/mfa/enable."""
    if user["mfa_enabled"]:
        raise HTTPException(409, "Two-factor authentication is already on. Turn it off first to enrol a new device.")
    secret = auth.new_totp_secret()
    store_of(request).begin_totp(user["id"], secret)
    return {"secret": secret, "otpauth_uri": auth.otpauth_uri(secret, user["email"])}


@router.post("/auth/mfa/enable")
def mfa_enable(body: MfaCodeIn, request: Request, user: dict = Depends(require_role(allow_unenrolled=True))):
    store = store_of(request)
    secret, enabled, _ = store.totp_state(user["id"])
    if enabled:
        raise HTTPException(409, "Two-factor authentication is already on.")
    step = auth.verify_totp(secret, body.code) if secret else None
    if step is None:
        raise HTTPException(400, "That code is not right. Check the time on your phone and try the next code.")
    store.enable_totp(user["id"], step)
    audit("auth.mfa_enabled", service="gateway", user_id=user["id"], role=user["role"], ip=_client_ip(request))
    return {"status": "mfa_enabled"}


@router.post("/auth/mfa/disable")
def mfa_disable(body: MfaDisableIn, request: Request, user: dict = Depends(require_role(allow_unenrolled=True))):
    """Needs BOTH the password and a current code, so a stolen session alone cannot switch two-factor off."""
    store = store_of(request)
    secret, enabled, last_step = store.totp_state(user["id"])
    found = store.credentials_for_email(user["email"])
    step = auth.verify_totp(secret, body.code, last_step) if (secret and enabled) else None
    if not enabled or found is None or not auth.verify_password(body.password, found[1]) or step is None:
        audit("auth.mfa_disable_failed", service="gateway", user_id=user["id"], ip=_client_ip(request))
        raise HTTPException(400, "Password or code is incorrect.")
    store.clear_totp(user["id"])
    audit("auth.mfa_disabled", service="gateway", user_id=user["id"], role=user["role"], ip=_client_ip(request))
    return {"status": "mfa_disabled"}


@router.get("/auth/me")
def me(user: dict = Depends(require_role(allow_unenrolled=True))):
    return public_user(user)


# ---------------------------------------------------------------- admin: manage staff accounts
@router.get("/admin/users")
def list_users(request: Request, _: dict = Depends(require_role("admin"))):
    return [public_user(u) | {"is_active": u["is_active"]} for u in store_of(request).list_users()]


@router.post("/admin/users", status_code=201)
def create_user(body: CreateUserIn, request: Request, admin: dict = Depends(require_role("admin"))):
    email = auth.normalize_email(body.email)
    _check_credentials_rules(email, body.password)
    if body.role == "doctor" and not body.doctor_id:
        raise HTTPException(400, "A doctor account must be linked to a doctor id.")
    try:
        user = store_of(request).create_user(email=email, password_hash=auth.hash_password(body.password),
                                             name=body.name.strip(), role=body.role, doctor_id=body.doctor_id)
    except EmailTaken:
        raise HTTPException(409, "An account with this e-mail already exists.") from None
    audit("admin.user_created", service="gateway", user_id=admin["id"], target_id=user["id"], role=user["role"],
          ip=_client_ip(request))
    return public_user(user)


def _set_active(request: Request, user_id: str, active: bool, admin: dict):
    if user_id == admin["id"] and not active:
        raise HTTPException(400, "You cannot deactivate your own account.")
    if not store_of(request).set_active(user_id, active):
        raise HTTPException(404, "User not found.")
    audit("admin.user_activated" if active else "admin.user_deactivated", service="gateway", user_id=admin["id"],
          target_id=user_id, ip=_client_ip(request))
    return {"status": "active" if active else "deactivated"}


@router.post("/admin/users/{user_id}/reset-password")
def reset_password(user_id: str, body: ResetPasswordIn, request: Request,
                   admin: dict = Depends(require_role("admin"))):
    """Admin sets a new password for another account (for example after a suspected compromise). All of that
    person's sessions end immediately. Admins change their own password through /auth/change-password."""
    if user_id == admin["id"]:
        raise HTTPException(400, "Use change-password for your own account.")
    problem = auth.password_problem(body.new_password)
    if problem:
        raise HTTPException(400, problem)
    if not store_of(request).set_password(user_id, auth.hash_password(body.new_password)):
        raise HTTPException(404, "User not found.")
    audit("admin.password_reset", service="gateway", user_id=admin["id"], target_id=user_id, ip=_client_ip(request))
    return {"status": "password_reset"}


@router.post("/admin/users/{user_id}/reset-mfa")
def reset_mfa(user_id: str, request: Request, admin: dict = Depends(require_role("admin"))):
    """For a lost phone: switch off someone's two-factor and end their sessions; they enrol again after signing in."""
    if not store_of(request).clear_totp(user_id, end_sessions=True):
        raise HTTPException(404, "User not found.")
    audit("admin.mfa_reset", service="gateway", user_id=admin["id"], target_id=user_id, ip=_client_ip(request))
    return {"status": "mfa_reset"}


@router.post("/admin/users/{user_id}/deactivate")
def deactivate(user_id: str, request: Request, admin: dict = Depends(require_role("admin"))):
    return _set_active(request, user_id, False, admin)


@router.post("/admin/users/{user_id}/activate")
def activate(user_id: str, request: Request, admin: dict = Depends(require_role("admin"))):
    return _set_active(request, user_id, True, admin)
