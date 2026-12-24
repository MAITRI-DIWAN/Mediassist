"""Regression tests for the high-priority security fixes (client IP, cookie default, password change/reset, audit)."""
import logging
from types import SimpleNamespace

from common import audit as audit_mod
from services.gateway import auth
from services.gateway.routes_auth import COOKIE_NAME, _client_ip
from tests.helpers import DEMO_USERS, make_stack

PATIENT = "patient.a@mediassist.test"
ADMIN = "admin@mediassist.test"
NEW_PW = "Brand-new-pass-2026"


def req(peer, xff=None):
    headers = {"x-forwarded-for": xff} if xff else {}
    return SimpleNamespace(client=SimpleNamespace(host=peer), headers=headers)


def test_client_ip_ignores_forwarded_header_from_untrusted_peer():
    assert _client_ip(req("203.0.113.9", "1.2.3.4")) == "203.0.113.9"


def test_client_ip_uses_forwarded_header_from_trusted_proxy():
    assert _client_ip(req("127.0.0.1", "198.51.100.7")) == "198.51.100.7"
    # a client-supplied fake hop sits to the LEFT of the address the proxy appended, so it is never chosen
    assert _client_ip(req("127.0.0.1", "6.6.6.6, 198.51.100.7")) == "198.51.100.7"
    assert _client_ip(req("127.0.0.1")) == "127.0.0.1"


def test_rate_limiter_lookups_do_not_grow_memory_and_idle_keys_are_evicted():
    now = [0.0]
    lim = auth.RateLimiter(2, 60, clock=lambda: now[0])
    for i in range(50):
        lim.allowed(f"k{i}")
    assert len(lim._hits) == 0
    lim.record_failure("a")
    now[0] = 100
    assert lim.allowed("a") == (True, 0) and len(lim._hits) == 0


def test_cookie_is_secure_unless_dev(monkeypatch):
    import importlib
    import common.config as cfg
    monkeypatch.setenv("MEDIASSIST_ENV", "production")  # (.env would otherwise fill in an unset value)
    monkeypatch.setenv("INTERNAL_TOKEN", "k" * 40)
    monkeypatch.delenv("COOKIE_SECURE", raising=False)
    assert importlib.reload(cfg).COOKIE_SECURE is True
    monkeypatch.setenv("MEDIASSIST_ENV", "dev")
    assert importlib.reload(cfg).COOKIE_SECURE is False
    monkeypatch.undo()
    importlib.reload(cfg)


def test_change_password_needs_current_ends_other_sessions_and_works():
    s = make_stack()
    a, other = s.client(PATIENT), s.client(PATIENT)
    wrong = a.post("/auth/change-password", json={"current_password": "nope-nope-1", "new_password": NEW_PW})
    assert wrong.status_code == 400
    ok = a.post("/auth/change-password", json={"current_password": DEMO_USERS[PATIENT]["password"], "new_password": NEW_PW})
    assert ok.status_code == 200 and COOKIE_NAME in ok.headers.get("set-cookie", "")
    assert a.get("/auth/me").status_code == 200          # this device got a fresh session
    assert other.get("/auth/me").status_code == 401      # every other device was signed out
    fresh = s.client()
    assert fresh.post("/auth/login", json={"email": PATIENT, "password": DEMO_USERS[PATIENT]["password"]}).status_code == 401
    assert fresh.post("/auth/login", json={"email": PATIENT, "password": NEW_PW}).status_code == 200


def test_change_password_rejects_weak_and_requires_login():
    s = make_stack()
    a = s.client(PATIENT)
    r = a.post("/auth/change-password", json={"current_password": DEMO_USERS[PATIENT]["password"], "new_password": "short1"})
    assert r.status_code == 400
    assert s.client().post("/auth/change-password", json={"current_password": "x", "new_password": NEW_PW}).status_code == 401


def test_admin_reset_password_ends_target_sessions_and_is_admin_only():
    s = make_stack()
    admin, patient = s.client(ADMIN), s.client(PATIENT)
    uid = patient.get("/auth/me").json()["id"]
    assert patient.post(f"/admin/users/{uid}/reset-password", json={"new_password": NEW_PW}).status_code == 403
    assert admin.post(f"/admin/users/{uid}/reset-password", json={"new_password": NEW_PW}).status_code == 200
    assert patient.get("/auth/me").status_code == 401
    assert s.client().post("/auth/login", json={"email": PATIENT, "password": NEW_PW}).status_code == 200
    assert admin.post("/admin/users/missing/reset-password", json={"new_password": NEW_PW}).status_code == 404
    me = admin.get("/auth/me").json()["id"]
    assert admin.post(f"/admin/users/{me}/reset-password", json={"new_password": NEW_PW}).status_code == 400


def test_audit_logger_has_a_handler_and_login_and_admin_events_are_recorded():
    assert audit_mod.log.handlers and audit_mod.log.level == logging.INFO
    records = []
    h = logging.Handler()
    h.emit = lambda r: records.append(r.getMessage())
    audit_mod.log.addHandler(h)
    try:
        s = make_stack()
        s.client().post("/auth/login", json={"email": PATIENT, "password": "wrong-password-1"})
        admin = s.client(ADMIN)
        uid = s.client(PATIENT).get("/auth/me").json()["id"]
        admin.post(f"/admin/users/{uid}/deactivate")
    finally:
        audit_mod.log.removeHandler(h)
    text = "\n".join(records)
    for event in ("auth.login_failed", "auth.login_ok", "admin.user_deactivated"):
        assert event in text
    assert PATIENT not in text and "wrong-password-1" not in text  # no e-mail or password in the audit trail


def test_trusted_proxies_can_be_cidr_ranges(monkeypatch):
    from services.gateway import routes_auth
    monkeypatch.setattr(routes_auth, "TRUSTED_PROXIES", ("172.28.0.0/24",))
    assert _client_ip(req("172.28.0.7", "198.51.100.7")) == "198.51.100.7"
    assert _client_ip(req("172.29.0.7", "198.51.100.7")) == "172.29.0.7"      # outside the range: header ignored
    assert _client_ip(req("not-an-ip", "198.51.100.7")) == "not-an-ip"
