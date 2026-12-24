"""Authentication, sessions, roles and CSRF at the gateway (real apps, in-process, real account database)."""
import pytest

from services.gateway import auth
from services.gateway.routes_auth import COOKIE_NAME
from tests.helpers import ADMIN, DEMO_USERS, DOCTOR, PATIENT_A, PATIENT_AB, STAFF, make_stack

NEW = {"name": "New Person", "email": "new.person@example.test", "password": "Str0ngPassw0rd"}


@pytest.fixture
def stack():
    return make_stack()


def cookie_header(response) -> str:
    return response.headers.get("set-cookie", "")


# ---------------------------------------------------------------- registration
def test_register_creates_a_patient_signs_in_and_sets_a_hardened_cookie(stack):
    c = stack.client()
    r = c.post("/auth/register", json=NEW)
    assert r.status_code == 201
    user = r.json()
    assert user["role"] == "patient" and user["patient_id"].startswith("patient-") and "password" not in str(user)
    cookie = cookie_header(r).lower()
    assert COOKIE_NAME in cookie and "httponly" in cookie and "samesite=lax" in cookie and "path=/" in cookie
    me = c.get("/auth/me")
    assert me.status_code == 200 and me.json()["email"] == NEW["email"]


def test_register_cannot_choose_a_role(stack):
    r = stack.client().post("/auth/register", json={**NEW, "role": "admin"})     # extra field is ignored
    assert r.status_code == 201 and r.json()["role"] == "patient"


@pytest.mark.parametrize("password,fragment", [
    ("short1", "at least 10"), ("onlyletterslong", "letter and one digit"), ("1234567890123", "letter and one digit"),
    ("password123", "too common"), ("x" * 129 + "1", "at most 128"),
])
def test_weak_passwords_are_rejected_with_a_helpful_message(stack, password, fragment):
    r = stack.client().post("/auth/register", json={**NEW, "password": password})
    assert r.status_code == 400 and fragment in r.json()["detail"]


@pytest.mark.parametrize("email", ["not-an-email", "a@b", "@x.com", "two words@x.com"])
def test_invalid_emails_are_rejected(stack, email):
    assert stack.client().post("/auth/register", json={**NEW, "email": email}).status_code == 400


def test_duplicate_email_is_rejected_case_insensitively_and_ids_are_unique(stack):
    c = stack.client()
    assert c.post("/auth/register", json=NEW).status_code == 201
    assert stack.client().post("/auth/register", json={**NEW, "email": NEW["email"].upper()}).status_code == 409
    other = stack.client().post("/auth/register", json={**NEW, "email": "another@example.test"}).json()
    assert other["patient_id"] != c.get("/auth/me").json()["patient_id"]


def test_registration_is_rate_limited(stack):
    limiters = {"login_account": auth.RateLimiter(5, 300), "login_ip": auth.RateLimiter(20, 300),
                "register": auth.RateLimiter(3, 3600)}
    s = make_stack(limiters=limiters)
    codes = [s.client().post("/auth/register", json={**NEW, "email": f"u{i}@example.test"}).status_code for i in range(5)]
    assert codes == [201, 201, 201, 429, 429]


def test_passwords_are_stored_hashed_never_in_plain_text(stack):
    stack.client().post("/auth/register", json=NEW)
    _, stored = stack.auth_store.credentials_for_email(NEW["email"])
    assert NEW["password"] not in stored and stored.startswith("$argon2id$")


# ---------------------------------------------------------------- login / logout / sessions
def test_login_logout_cycle_revokes_the_session_on_the_server(stack):
    c = stack.client(PATIENT_A)
    assert c.get("/auth/me").json()["role"] == "patient"
    token = c.cookies.get(COOKIE_NAME)
    assert c.post("/auth/logout").status_code == 200
    assert c.get("/auth/me").status_code == 401
    # even a copy of the old cookie is useless: the session is gone from the database, not just the browser
    stolen = stack.client()
    stolen.cookies.set(COOKIE_NAME, token)
    assert stolen.get("/auth/me").status_code == 401


def test_wrong_password_and_unknown_email_look_identical(stack):
    c = stack.client()
    wrong = c.post("/auth/login", json={"email": PATIENT_A, "password": "Wrong-Password-1"})
    unknown = c.post("/auth/login", json={"email": "nobody@example.test", "password": "Wrong-Password-1"})
    assert wrong.status_code == unknown.status_code == 401 and wrong.json() == unknown.json()
    assert COOKIE_NAME not in cookie_header(wrong)


def test_email_is_case_insensitive_at_login(stack):
    r = stack.client().post("/auth/login", json={"email": PATIENT_A.upper(), "password": DEMO_USERS[PATIENT_A]["password"]})
    assert r.status_code == 200


def test_login_is_rate_limited_per_account_but_not_for_other_accounts(stack):
    c = stack.client()
    bad = {"email": PATIENT_A, "password": "Wrong-Password-1"}
    assert [c.post("/auth/login", json=bad).status_code for _ in range(5)] == [401] * 5
    blocked = c.post("/auth/login", json={"email": PATIENT_A, "password": DEMO_USERS[PATIENT_A]["password"]})
    assert blocked.status_code == 429 and int(blocked.headers["Retry-After"]) > 0      # even the right password is refused
    ok = c.post("/auth/login", json={"email": PATIENT_AB, "password": DEMO_USERS[PATIENT_AB]["password"]})
    assert ok.status_code == 200


def test_successful_login_resets_the_failure_counter(stack):
    c = stack.client()
    for _ in range(4):
        c.post("/auth/login", json={"email": PATIENT_A, "password": "Wrong-Password-1"})
    assert c.post("/auth/login", json={"email": PATIENT_A, "password": DEMO_USERS[PATIENT_A]["password"]}).status_code == 200
    for _ in range(4):
        assert c.post("/auth/login", json={"email": PATIENT_A, "password": "Wrong-Password-1"}).status_code == 401


def test_logging_in_again_issues_a_new_session_and_ends_the_old_one(stack):
    c = stack.client(PATIENT_A)
    old = c.cookies.get(COOKIE_NAME)
    c.post("/auth/login", json={"email": PATIENT_A, "password": DEMO_USERS[PATIENT_A]["password"]})
    assert c.cookies.get(COOKIE_NAME) != old
    other = stack.client()
    other.cookies.set(COOKIE_NAME, old)
    assert other.get("/auth/me").status_code == 401


def test_expired_sessions_are_rejected(stack):
    user = stack.auth_store.credentials_for_email(PATIENT_A)[0]
    token = stack.auth_store.create_session(user["id"], ttl_hours=-1)               # already expired
    c = stack.client()
    c.cookies.set(COOKIE_NAME, token)
    assert c.get("/auth/me").status_code == 401
    assert stack.auth_store.purge_expired_sessions() == 1


def test_garbage_cookies_are_just_anonymous(stack):
    c = stack.client()
    c.cookies.set(COOKIE_NAME, "not-a-real-token")
    assert c.get("/auth/me").status_code == 401 and c.get("/doctors").status_code == 200


# ---------------------------------------------------------------- roles
def test_patient_routes_require_sign_in_and_the_patient_role(stack):
    anon = stack.client()
    assert anon.get("/appointments").status_code == 401
    for role_email in (ADMIN, STAFF, DOCTOR):                       # staff roles do not book/chat as patients
        c = stack.client(role_email)
        assert c.get("/appointments").status_code == 403
        assert c.post("/chat", json={"message": "hi"}).status_code == 403
    assert stack.client(PATIENT_A).get("/appointments").status_code == 200


def test_public_directory_works_without_signing_in_for_everyone(stack):
    assert stack.client().get("/doctors").status_code == 200
    assert stack.client(ADMIN).get("/doctors").status_code == 200


def test_admin_endpoints_are_admin_only(stack):
    assert stack.client().get("/admin/users").status_code == 401
    for email in (PATIENT_A, STAFF, DOCTOR):
        assert stack.client(email).get("/admin/users").status_code == 403
    users = stack.client(ADMIN).get("/admin/users").json()
    assert len(users) == len(DEMO_USERS) and all("password" not in str(u) for u in users)


def test_admin_creates_staff_accounts_who_can_then_sign_in(stack):
    admin = stack.client(ADMIN)
    body = {"name": "New Doctor", "email": "new.doctor@example.test", "password": "Doct0rPassword1", "role": "doctor", "doctor_id": "doc-02"}
    created = admin.post("/admin/users", json=body)
    assert created.status_code == 201 and created.json()["role"] == "doctor" and created.json()["doctor_id"] == "doc-02"
    c = stack.client()
    assert c.post("/auth/login", json={"email": body["email"], "password": body["password"]}).json()["role"] == "doctor"
    assert admin.post("/admin/users", json=body).status_code == 409
    assert admin.post("/admin/users", json={**body, "email": "x2@example.test", "role": "patient"}).status_code == 422
    assert admin.post("/admin/users", json={**body, "email": "x3@example.test", "doctor_id": None}).status_code == 400


def test_deactivating_an_account_locks_it_out_immediately(stack):
    victim = stack.client(PATIENT_AB)
    assert victim.get("/appointments").status_code == 200
    admin = stack.client(ADMIN)
    uid = victim.get("/auth/me").json()["id"]
    assert admin.post(f"/admin/users/{uid}/deactivate").status_code == 200
    assert victim.get("/auth/me").status_code == 401 and victim.get("/appointments").status_code == 401   # live session killed
    relog = stack.client().post("/auth/login", json={"email": PATIENT_AB, "password": DEMO_USERS[PATIENT_AB]["password"]})
    assert relog.status_code == 401
    assert admin.post(f"/admin/users/{uid}/activate").status_code == 200
    assert stack.client(PATIENT_AB).get("/auth/me").status_code == 200


def test_admin_cannot_deactivate_themselves_or_unknown_users(stack):
    admin = stack.client(ADMIN)
    me = admin.get("/auth/me").json()["id"]
    assert admin.post(f"/admin/users/{me}/deactivate").status_code == 400
    assert admin.post("/admin/users/does-not-exist/deactivate").status_code == 404


# ---------------------------------------------------------------- CSRF
@pytest.mark.parametrize("method,path,body", [
    ("POST", "/auth/login", {"email": PATIENT_A, "password": "x"}), ("POST", "/auth/register", NEW),
    ("POST", "/auth/logout", None), ("POST", "/appointments", {"slot_id": "slot-301"}),
    ("DELETE", "/appointments/slot-202", None), ("POST", "/chat", {"message": "hi"}),
])
def test_state_changing_requests_need_the_custom_header(stack, method, path, body):
    signed_in = stack.client(PATIENT_A)
    r = signed_in.request(method, path, json=body, headers={"x-requested-by": ""})
    assert r.status_code == 403, f"{method} {path} accepted without the CSRF header"


def test_reads_do_not_need_the_csrf_header(stack):
    c = stack.client(PATIENT_A)
    c.headers.pop("X-Requested-By", None)
    assert c.get("/auth/me").status_code == 200 and c.get("/appointments").status_code == 200


# ---------------------------------------------------------------- identity cannot be spoofed
def test_client_supplied_identity_headers_and_demo_header_are_ignored(stack):
    anon = stack.client()
    spoof = {"X-Patient-Id": "patient-002", "X-Demo-Patient": "patient-002", "X-User-Role": "admin", "X-Internal-Token": "dev-internal-token"}
    assert anon.get("/appointments", headers=spoof).status_code == 401
    c = stack.client(PATIENT_A)
    got = c.get("/appointments", headers=spoof).json()
    assert [a["id"] for a in got] == ["slot-202"]                        # patient-001's own booking, not patient-002's slot-103
    assert c.get("/admin/users", headers=spoof).status_code == 403


def test_patients_only_ever_see_their_own_data_through_the_gateway(stack):
    a, ab = stack.client(PATIENT_A), stack.client(PATIENT_AB)
    assert [x["id"] for x in a.get("/appointments").json()] == ["slot-202"]
    assert [x["id"] for x in ab.get("/appointments").json()] == ["slot-103"]
    assert ab.delete("/appointments/slot-202").status_code == 404        # not theirs
    assert a.get("/appointments").json()[0]["id"] == "slot-202"
    new = stack.client()
    new.post("/auth/register", json=NEW)
    assert new.get("/appointments").json() == []                          # a brand-new patient starts with nothing


# ---------------------------------------------------------------- unit: auth helpers
def test_password_hashing_roundtrip_and_failure_modes():
    h = auth.hash_password("Correct-Horse-9")
    assert auth.verify_password("Correct-Horse-9", h) and not auth.verify_password("wrong", h)
    assert auth.hash_password("Correct-Horse-9") != h                     # salted
    assert not auth.verify_password("x", "not-a-hash")                    # corrupt hash: False, not an exception


def test_rate_limiter_window_slides():
    now = [0.0]
    lim = auth.RateLimiter(2, 60, clock=lambda: now[0])
    assert lim.allowed("k") == (True, 0)
    lim.record_failure("k"); lim.record_failure("k")
    ok, retry = lim.allowed("k")
    assert not ok and 1 <= retry <= 61
    now[0] = 61.0
    assert lim.allowed("k") == (True, 0)
    lim.record_failure("k"); lim.record_failure("k"); lim.reset("k")
    assert lim.allowed("k") == (True, 0)
