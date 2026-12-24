"""The two critical defaults: no default internal token and no demo accounts outside dev."""
import importlib
import json
import subprocess
import sys

import pytest

import common.config as cfg
from services.gateway import store as store_mod
from services.gateway.store import DEMO_USERS_FILE, AuthStore


@pytest.fixture
def restore_config(monkeypatch):
    yield
    monkeypatch.undo()          # environment first, then re-read it: back to the test-suite settings (dev)
    importlib.reload(cfg)


def test_missing_internal_token_stops_startup_outside_dev(monkeypatch, restore_config):
    monkeypatch.setenv("MEDIASSIST_ENV", "production")
    monkeypatch.delenv("INTERNAL_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="INTERNAL_TOKEN"):
        importlib.reload(cfg)


@pytest.mark.parametrize("token", ["dev-internal-token", "short", "x" * 31])
def test_weak_or_known_internal_token_is_refused_outside_dev(monkeypatch, restore_config, token):
    monkeypatch.setenv("MEDIASSIST_ENV", "production")
    monkeypatch.setenv("INTERNAL_TOKEN", token)
    with pytest.raises(RuntimeError, match="INTERNAL_TOKEN"):
        importlib.reload(cfg)


def test_strong_token_is_accepted_outside_dev_and_dev_keeps_its_default(monkeypatch, restore_config):
    monkeypatch.setenv("MEDIASSIST_ENV", "production")
    monkeypatch.setenv("INTERNAL_TOKEN", "k" * 40)
    assert importlib.reload(cfg).INTERNAL_TOKEN == "k" * 40
    monkeypatch.setenv("MEDIASSIST_ENV", "dev")
    monkeypatch.delenv("INTERNAL_TOKEN", raising=False)
    assert importlib.reload(cfg).INTERNAL_TOKEN == "dev-internal-token"


def test_demo_seed_flag_is_ignored_outside_dev(monkeypatch, restore_config):
    monkeypatch.setenv("MEDIASSIST_ENV", "production")
    monkeypatch.setenv("INTERNAL_TOKEN", "k" * 40)
    monkeypatch.setenv("SEED_DEMO_USERS", "true")
    assert importlib.reload(cfg).SEED_DEMO_USERS is False


def test_seeding_demo_users_does_nothing_outside_dev(monkeypatch):
    monkeypatch.setattr(store_mod, "IS_DEV", False)
    s = AuthStore()
    assert s.seed_demo_users() == 0 and s.count_users() == 0


def test_old_demo_accounts_are_switched_off_outside_dev(monkeypatch):
    s = AuthStore()
    assert s.seed_demo_users() > 0                       # dev: seeded
    monkeypatch.setattr(store_mod, "IS_DEV", False)
    real = s.create_user(email="real.person@example.test", password_hash="x", name="Real", role="admin")
    n = s.deactivate_demo_accounts()
    assert n == len(json.loads(DEMO_USERS_FILE.read_text(encoding="utf-8")))
    users = {u["email"]: u for u in s.list_users()}
    assert users["admin@mediassist.test"]["is_active"] is False
    assert users[real["email"]]["is_active"] is True


def test_service_really_refuses_to_start_without_a_token_outside_dev():
    env = {"MEDIASSIST_ENV": "production", "PATH": "", "SystemRoot": "C:\\Windows"}
    r = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, '.'); import common.config"],
                       capture_output=True, text=True, env=env)
    assert r.returncode != 0 and "INTERNAL_TOKEN" in r.stderr
