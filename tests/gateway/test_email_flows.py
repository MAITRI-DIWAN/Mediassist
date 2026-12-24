"""E-mail verification, forgot/reset password, and no account enumeration."""
import re
from datetime import timedelta

import pytest

from common import mailer
from services.gateway import routes_auth
from tests.helpers import DEMO_USERS, PATIENT_A, make_stack

NEW = {"name": "New Person", "email": "new.person@example.test", "password": "Str0ngPassw0rd"}
NEW_PW = "Another-Str0ng-pass"


@pytest.fixture(autouse=True)
def clean_outbox():
    mailer.sent.clear()
    yield
    mailer.sent.clear()


@pytest.fixture
def verifying(monkeypatch):
    monkeypatch.setattr(routes_auth, "EMAIL_VERIFICATION", True)


def token_from_last_mail() -> str:
    return re.search(r"token=([\w-]+)", mailer.sent[-1]["body"]).group(1)


# ---------------------------------------------------------------- verification
def test_register_with_verification_sends_a_link_and_does_not_sign_in(verifying):
    s = make_stack()
    c = s.client()
    r = c.post("/auth/register", json=NEW)
    assert r.status_code == 202 and r.json() == {"status": "verification_sent"} and "set-cookie" not in r.headers
    assert c.get("/auth/me").status_code == 401
    assert mailer.sent[-1]["to"] == NEW["email"] and "verify-email?token=" in mailer.sent[-1]["body"]


def test_cannot_sign_in_until_verified_then_can(verifying):
    s = make_stack()
    s.client().post("/auth/register", json=NEW)
    creds = {"email": NEW["email"], "password": NEW["password"]}
    blocked = s.client().post("/auth/login", json=creds)
    assert blocked.status_code == 403 and "confirm your e-mail" in blocked.json()["detail"]
    assert s.client().post("/auth/verify-email", json={"token": token_from_last_mail()}).status_code == 200
    assert s.client().post("/auth/login", json=creds).status_code == 200


def test_verification_link_is_single_use_and_garbage_is_refused(verifying):
    s = make_stack()
    s.client().post("/auth/register", json=NEW)
    tok = token_from_last_mail()
    assert s.client().post("/auth/verify-email", json={"token": tok}).status_code == 200
    assert s.client().post("/auth/verify-email", json={"token": tok}).status_code == 400
    assert s.client().post("/auth/verify-email", json={"token": "x" * 40}).status_code == 400


def test_expired_verification_link_is_refused(verifying):
    s = make_stack()
    s.client().post("/auth/register", json=NEW)
    user = s.auth_store.user_by_email(NEW["email"])
    tok = s.auth_store.create_email_token(user["id"], "verify", timedelta(seconds=-1))
    assert s.client().post("/auth/verify-email", json={"token": tok}).status_code == 400


def test_registering_an_existing_address_looks_identical_and_warns_the_owner(verifying):
    s = make_stack()
    fresh = s.client().post("/auth/register", json=NEW)
    again = s.client().post("/auth/register", json=NEW)
    existing_demo = s.client().post("/auth/register", json={**NEW, "email": PATIENT_A})
    assert fresh.status_code == again.status_code == existing_demo.status_code == 202
    assert fresh.json() == again.json() == existing_demo.json()
    assert "already exists" in mailer.sent[-1]["body"] and mailer.sent[-1]["to"] == PATIENT_A


def test_without_verification_registration_still_signs_in_directly():
    s = make_stack()
    r = s.client().post("/auth/register", json=NEW)
    assert r.status_code == 201 and "set-cookie" in r.headers and not mailer.sent


def test_resend_verification_never_reveals_accounts(verifying):
    s = make_stack()
    s.client().post("/auth/register", json=NEW)
    mailer.sent.clear()
    known = s.client().post("/auth/resend-verification", json={"email": NEW["email"]})
    unknown = s.client().post("/auth/resend-verification", json={"email": "nobody@example.test"})
    assert known.status_code == unknown.status_code == 202 and known.json() == unknown.json()
    assert len(mailer.sent) == 1 and mailer.sent[0]["to"] == NEW["email"]


# ---------------------------------------------------------------- forgot / reset password
def test_forgot_password_answer_is_identical_for_known_and_unknown_addresses():
    s = make_stack()
    known = s.client().post("/auth/forgot-password", json={"email": PATIENT_A})
    unknown = s.client().post("/auth/forgot-password", json={"email": "nobody@example.test"})
    assert known.status_code == unknown.status_code == 202 and known.json() == unknown.json()
    assert [m["to"] for m in mailer.sent] == [PATIENT_A]


def test_reset_with_link_changes_password_ends_sessions_and_link_is_single_use():
    s = make_stack()
    victim = s.client(PATIENT_A)
    s.client().post("/auth/forgot-password", json={"email": PATIENT_A})
    tok = token_from_last_mail()
    assert s.client().post("/auth/reset-password", json={"token": tok, "new_password": NEW_PW}).status_code == 200
    assert victim.get("/auth/me").status_code == 401                          # old sessions are gone
    assert s.client().post("/auth/login", json={"email": PATIENT_A, "password": DEMO_USERS[PATIENT_A]["password"]}).status_code == 401
    assert s.client().post("/auth/login", json={"email": PATIENT_A, "password": NEW_PW}).status_code == 200
    assert s.client().post("/auth/reset-password", json={"token": tok, "new_password": NEW_PW + "x"}).status_code == 400


def test_reset_refuses_weak_passwords_without_burning_the_link():
    s = make_stack()
    s.client().post("/auth/forgot-password", json={"email": PATIENT_A})
    tok = token_from_last_mail()
    assert s.client().post("/auth/reset-password", json={"token": tok, "new_password": "short1"}).status_code == 400
    assert s.client().post("/auth/reset-password", json={"token": tok, "new_password": NEW_PW}).status_code == 200


def test_a_newer_reset_link_replaces_the_older_one():
    s = make_stack()
    s.client().post("/auth/forgot-password", json={"email": PATIENT_A})
    old = token_from_last_mail()
    s.client().post("/auth/forgot-password", json={"email": PATIENT_A})
    assert s.client().post("/auth/reset-password", json={"token": old, "new_password": NEW_PW}).status_code == 400
    assert s.client().post("/auth/reset-password", json={"token": token_from_last_mail(), "new_password": NEW_PW}).status_code == 200


def test_a_verification_token_cannot_be_used_to_reset_a_password(verifying):
    s = make_stack()
    s.client().post("/auth/register", json=NEW)
    tok = token_from_last_mail()
    assert s.client().post("/auth/reset-password", json={"token": tok, "new_password": NEW_PW}).status_code == 400


def test_deactivated_accounts_get_no_reset_mail():
    s = make_stack()
    uid = s.auth_store.user_by_email(PATIENT_A)["id"]
    s.auth_store.set_active(uid, False)
    s.client().post("/auth/forgot-password", json={"email": PATIENT_A})
    assert not mailer.sent


def test_reset_requests_are_throttled_per_address():
    s = make_stack()
    codes = [s.client().post("/auth/forgot-password", json={"email": PATIENT_A}).status_code for _ in range(5)]
    assert codes == [202, 202, 202, 429, 429]


def test_mail_server_failure_does_not_change_the_answer(monkeypatch):
    import smtplib
    monkeypatch.setattr(mailer, "SMTP_HOST", "smtp.invalid")
    monkeypatch.setattr(smtplib, "SMTP", lambda *a, **k: (_ for _ in ()).throw(OSError("down")))
    s = make_stack()
    assert s.client().post("/auth/forgot-password", json={"email": PATIENT_A}).status_code == 202


def test_mail_is_required_outside_dev(monkeypatch):
    monkeypatch.setattr(mailer, "IS_DEV", False)
    monkeypatch.setattr(mailer, "SMTP_HOST", "")
    with pytest.raises(RuntimeError, match="SMTP_HOST"):
        mailer.check_configured()
