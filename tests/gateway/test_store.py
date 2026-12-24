"""AuthStore: accounts and sessions at the database level (SQLite file; set TEST_DATABASE_URL-style PostgreSQL later)."""
import hashlib

import pytest
from sqlalchemy import select, text

from services.gateway import auth
from services.gateway.models import SessionRow, UserRow
from services.gateway.store import AuthStore, EmailTaken


@pytest.fixture
def store(tmp_path):
    return AuthStore(f"sqlite:///{(tmp_path / 'auth.db').as_posix()}")


def make_user(store, email="a@example.test", role="patient", **kw):
    return store.create_user(email=email, password_hash=auth.hash_password("Passw0rd-long"), name="A", role=role, **kw)


def test_user_views_never_contain_the_password_hash(store):
    user = make_user(store)
    assert "password" not in " ".join(user) and "hash" not in " ".join(user)
    assert all("hash" not in " ".join(u) for u in store.list_users()) and "hash" not in " ".join(store.get_user(user["id"]))


def test_email_is_unique_case_insensitively_and_stored_lower_case(store):
    make_user(store, "Mixed.Case@Example.test")
    with pytest.raises(EmailTaken):
        make_user(store, "mixed.case@example.test")
    assert store.credentials_for_email("MIXED.CASE@EXAMPLE.TEST")[0]["email"] == "mixed.case@example.test"


def test_patients_get_unique_patient_ids_and_staff_do_not(store):
    p1, p2 = make_user(store, "p1@x.test"), make_user(store, "p2@x.test")
    assert p1["patient_id"] != p2["patient_id"] and p1["patient_id"].startswith("patient-")
    assert make_user(store, "s@x.test", role="staff")["patient_id"] is None


def test_unknown_roles_are_refused_by_code_and_by_the_database(store):
    with pytest.raises(ValueError):
        make_user(store, role="superuser")
    with store.session() as s, pytest.raises(Exception):                 # the CHECK constraint is the second line of defence
        s.execute(text("INSERT INTO users (id,email,password_hash,name,role,is_active,created_at) "
                       "VALUES ('x','x@x.test','h','n','superuser',1,'2026-01-01')"))
        s.commit()


def test_raw_session_tokens_are_never_stored_only_their_hash(store):
    user = make_user(store)
    token = store.create_session(user["id"], 1)
    with store.session() as s:
        stored = s.scalars(select(SessionRow.token_hash)).all()
    assert stored == [hashlib.sha256(token.encode()).hexdigest()] and token not in stored
    assert store.user_for_session(token)["id"] == user["id"]


def test_sessions_are_unique_expire_and_end(store):
    user = make_user(store)
    t1, t2 = store.create_session(user["id"], 1), store.create_session(user["id"], 1)
    assert t1 != t2 and len(t1) >= 40
    assert store.user_for_session(None) is None and store.user_for_session("") is None and store.user_for_session("bogus") is None
    store.end_session(t1)
    assert store.user_for_session(t1) is None and store.user_for_session(t2) is not None
    expired = store.create_session(user["id"], -1)
    assert store.user_for_session(expired) is None
    assert store.purge_expired_sessions() == 1 and store.user_for_session(t2) is not None


def test_deactivating_a_user_ends_all_their_sessions_and_blocks_new_lookups(store):
    user = make_user(store)
    tokens = [store.create_session(user["id"], 1) for _ in range(3)]
    assert store.set_active(user["id"], False) is True
    assert all(store.user_for_session(t) is None for t in tokens)
    with store.session() as s:
        assert s.scalars(select(SessionRow)).all() == []
    assert store.set_active("missing", False) is False


def test_deleting_a_user_cascades_to_their_sessions(store):
    user = make_user(store)
    store.create_session(user["id"], 1)
    with store.session() as s:
        s.delete(s.get(UserRow, user["id"]))
        s.commit()
        assert s.scalars(select(SessionRow)).all() == []


def test_demo_seed_only_runs_in_an_empty_database_and_keeps_existing_accounts(store):
    assert store.seed_demo_users() == 6 and store.count_users() == 6
    assert store.seed_demo_users() == 0 and store.count_users() == 6
    other = AuthStore()
    make_user(other, "real@customer.test")
    assert other.seed_demo_users() == 0 and other.count_users() == 1            # never mixes demo accounts into real data


def test_accounts_and_sessions_survive_a_restart(tmp_path):
    url = f"sqlite:///{(tmp_path / 'persist.db').as_posix()}"
    s1 = AuthStore(url)
    user = make_user(s1)
    token = s1.create_session(user["id"], 1)
    s1.dispose()
    s2 = AuthStore(url)
    assert s2.user_for_session(token)["email"] == "a@example.test"
    assert auth.verify_password("Passw0rd-long", s2.credentials_for_email("a@example.test")[1])
