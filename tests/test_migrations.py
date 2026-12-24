"""The Alembic migrations must build exactly the schema the models describe (so production, which does not auto-create
tables, ends up with the same database the tests run on)."""
import subprocess
import sys

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect

from services.appointments.models import Base as AppointmentsBase
from services.billing.models import Base as BillingBase
from services.gateway.models import Base as GatewayBase
from services.records.models import Base as RecordsBase

ROOT = __file__.rsplit("tests", 1)[0]


def upgrade(name: str, url: str) -> None:
    r = subprocess.run([sys.executable, "-m", "alembic", "-n", name, "-x", f"url={url}", "upgrade", "head"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


@pytest.mark.parametrize("name,base", [("gateway", GatewayBase), ("appointments", AppointmentsBase),
                                  ("records", RecordsBase), ("billing", BillingBase)])
def test_migrations_build_the_same_schema_as_the_models(tmp_path, name, base):
    url = f"sqlite:///{(tmp_path / (name + '.db')).as_posix()}"
    upgrade(name, url)
    engine = create_engine(url)
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn, opts={"compare_type": True}), base.metadata)
    engine.dispose()
    assert diff == [], f"models and migrations disagree: {diff}"


def test_upgrade_is_repeatable(tmp_path):
    url = f"sqlite:///{(tmp_path / 'g.db').as_posix()}"
    upgrade("gateway", url)
    upgrade("gateway", url)  # already at head: must be a no-op, not an error


def test_stores_work_on_a_migrated_database_without_creating_tables(tmp_path, monkeypatch):
    import services.appointments.store as appt_store
    import services.gateway.store as gw_store

    monkeypatch.setattr(appt_store, "AUTO_CREATE_TABLES", False)
    monkeypatch.setattr(gw_store, "AUTO_CREATE_TABLES", False)
    gw_url, ap_url = (f"sqlite:///{(tmp_path / n).as_posix()}" for n in ("g.db", "a.db"))
    upgrade("gateway", gw_url)
    upgrade("appointments", ap_url)
    users = gw_store.AuthStore(gw_url).create_user(email="a@b.test", password_hash="x", name="A", role="patient")
    assert users["email"] == "a@b.test"
    assert appt_store.Store(ap_url).specialties()          # seeded into the migrated schema


def test_without_migrations_production_does_not_silently_create_tables(tmp_path, monkeypatch):
    import services.gateway.store as gw_store

    monkeypatch.setattr(gw_store, "AUTO_CREATE_TABLES", False)
    url = f"sqlite:///{(tmp_path / 'empty.db').as_posix()}"
    gw_store.AuthStore(url)
    assert "users" not in inspect(create_engine(url)).get_table_names()
