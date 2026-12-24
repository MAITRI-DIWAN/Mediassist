"""Two-factor sign-in (TOTP), enforcement for staff roles, and database-backed rate limits."""
import time

import pytest
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from services.gateway import auth, routes_auth
from services.gateway.limiter_db import DbRateLimiter
from services.gateway.models import Base
from services.gateway.store import AuthStore
from tests.helpers import ADMIN, DEMO_USERS, PATIENT_A, make_stack


def code_now(secret, offset=0):
    return auth._totp_code(secret, int(time.time() // auth.TOTP_STEP) + offset)


def enrol(client):
    secret = client.post("/auth/mfa/setup").json()["secret"]
    assert client.post("/auth/mfa/enable", json={"code": code_now(secret)}).status_code == 200
    return secret


def login(stack, email, code=None):
    body = {"email": email, "password": DEMO_USERS[email]["password"]}
    if code:
        body["code"] = code
    return stack.client().post("/auth/login", json=body)


# ---------------------------------------------------------------- the TOTP maths
def test_totp_matches_rfc6238_test_vector():
    import base64
    secret = base64.b32encode(b"12345678901234567890").decode()
    assert auth.verify_totp(secret, "287082", now=59) == 1           # RFC 6238 appendix B, T=59, SHA-1 (last 6 digits)


def test_totp_rejects_bad_old_and_replayed_codes():
    secret = auth.new_totp_secret()
    now = 1_000_000.0
    good = auth._totp_code(secret, int(now // 30))
    assert auth.verify_totp(secret, good, now=now) == int(now // 30)
    assert auth.verify_totp(secret, good, last_step=int(now // 30), now=now) is None      # already used
    assert auth.verify_totp(secret, auth._totp_code(secret, int(now // 30) - 5), now=now) is None  # too old
    assert auth.verify_totp(secret, "abc123", now=now) is None and auth.verify_totp(secret, "", now=now) is None


# ---------------------------------------------------------------- sign-in flow
def test_enrolment_then_login_needs_the_code():
    s = make_stack()
    c = s.client(ADMIN)
    secret = enrol(c)
    assert c.get("/auth/me").json()["mfa_enabled"] is True

    asked = login(s, ADMIN)
    assert asked.status_code == 401 and asked.json()["detail"] == routes_auth.MFA_PROMPT
    assert "set-cookie" not in asked.headers
    assert login(s, ADMIN, "000000").status_code == 401
    ok = login(s, ADMIN, code_now(secret, 1))
    assert ok.status_code == 200 and "mediassist_session" in ok.headers["set-cookie"]


def test_a_used_code_cannot_be_used_again():
    s = make_stack()
    secret = enrol(s.client(ADMIN))
    code = code_now(secret, 1)
    assert login(s, ADMIN, code).status_code == 200
    assert login(s, ADMIN, code).status_code == 401


def test_wrong_codes_are_throttled():
    s = make_stack()
    enrol(s.client(ADMIN))
    codes = [login(s, ADMIN, "000000").status_code for _ in range(6)]
    assert codes[:5] == [401] * 5 and codes[5] == 429


def test_setup_alone_does_not_switch_mfa_on_and_bad_code_is_refused():
    s = make_stack()
    c = s.client(PATIENT_A)
    c.post("/auth/mfa/setup")
    assert c.post("/auth/mfa/enable", json={"code": "123456"}).status_code == 400
    assert login(s, PATIENT_A).status_code == 200                      # still password-only until a code was confirmed


def test_disabling_needs_password_and_a_current_code():
    s = make_stack()
    c = s.client(PATIENT_A)
    secret = enrol(c)
    pw = DEMO_USERS[PATIENT_A]["password"]
    assert c.post("/auth/mfa/disable", json={"password": "wrong-password-1", "code": code_now(secret, 1)}).status_code == 400
    assert c.post("/auth/mfa/disable", json={"password": pw, "code": "000000"}).status_code == 400
    assert c.post("/auth/mfa/disable", json={"password": pw, "code": code_now(secret, 1)}).status_code == 200
    assert login(s, PATIENT_A).status_code == 200


def test_admin_can_reset_a_lost_device_and_only_admins():
    s = make_stack()
    p = s.client(PATIENT_A)
    enrol(p)
    uid = p.get("/auth/me").json()["id"]
    assert p.post(f"/admin/users/{uid}/reset-mfa").status_code == 403
    assert s.client(ADMIN).post(f"/admin/users/{uid}/reset-mfa").status_code == 200
    assert p.get("/auth/me").status_code == 401                       # their sessions ended
    assert login(s, PATIENT_A).status_code == 200                     # password only again


# ---------------------------------------------------------------- enforcement for staff roles
def test_staff_without_mfa_are_blocked_from_privileged_endpoints_when_enforced(monkeypatch):
    s = make_stack()
    admin = s.client(ADMIN)
    monkeypatch.setattr(routes_auth, "MFA_ENFORCED", True)
    assert admin.get("/admin/users").status_code == 403
    assert admin.get("/auth/me").status_code == 200                   # can still see who they are and enrol
    enrol(admin)
    assert admin.get("/admin/users").status_code == 200
    assert s.client(PATIENT_A).get("/appointments").status_code == 200  # patients are not forced


# ---------------------------------------------------------------- upgrade of an existing database
def test_existing_database_without_mfa_columns_is_upgraded(tmp_path):
    url = f"sqlite:///{(tmp_path / 'old.db').as_posix()}"
    eng = create_engine(url)
    Base.metadata.create_all(eng)
    with eng.begin() as c:
        for col in ("totp_secret", "totp_enabled", "totp_last_step"):
            c.exec_driver_sql(f"ALTER TABLE users DROP COLUMN {col}")
    eng.dispose()
    store = AuthStore(url)                                            # must add the columns, not crash
    u = store.create_user(email="a@b.test", password_hash="x", name="A", role="patient")
    assert u["mfa_enabled"] is False
    store.dispose()


# ---------------------------------------------------------------- shared (database) rate limits
def _engine():
    eng = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(eng)
    return eng


def test_db_limiter_blocks_then_expires_and_resets():
    now = [1000.0]
    eng = _engine()
    lim = DbRateLimiter("t", 2, 60, lambda: eng, clock=lambda: now[0])
    assert lim.allowed("k") == (True, 0)
    lim.record_failure("k"); lim.record_failure("k")
    ok, retry = lim.allowed("k")
    assert not ok and 1 <= retry <= 61
    assert lim.allowed("other") == (True, 0)
    now[0] += 61
    assert lim.allowed("k") == (True, 0)
    lim.record_failure("k"); lim.record_failure("k"); lim.reset("k")
    assert lim.allowed("k") == (True, 0)


def test_two_limiters_on_one_database_share_counts_like_two_workers():
    eng = _engine()
    a = DbRateLimiter("login", 2, 60, lambda: eng)
    b = DbRateLimiter("login", 2, 60, lambda: eng)                    # a second worker process
    a.record_failure("ip"); b.record_failure("ip")
    assert a.allowed("ip")[0] is False and b.allowed("ip")[0] is False


def test_db_backend_is_used_when_configured(monkeypatch):
    monkeypatch.setattr(routes_auth, "RATE_LIMIT_BACKEND", "db")
    lims = routes_auth.make_limiters(lambda: None)
    assert all(isinstance(v, DbRateLimiter) for v in lims.values())
    monkeypatch.setattr(routes_auth, "RATE_LIMIT_BACKEND", "memory")
    assert all(isinstance(v, auth.RateLimiter) for v in routes_auth.make_limiters(lambda: None).values())
