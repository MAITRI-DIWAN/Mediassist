"""Database admin. Reads connection URLs from .env / the environment. The password is never printed.

  python scripts/db.py status [--db gateway]       which database is configured and what is in it
  python scripts/db.py create-db [--db gateway]    PostgreSQL only: CREATE DATABASE if missing (needs CREATEDB rights)
  python scripts/db.py init [--db gateway]         create tables and seed an EMPTY database (safe to repeat)
  python scripts/db.py reset --yes [--db gateway]  DROP all tables and reseed (destroys data)
  python scripts/db.py create-admin --email you@example.org [--name "Your Name"]
                                                   create the first real admin (asks for the password, never echoed).
                                                   This is how production gets an admin: demo accounts are dev-only.

--db appointments (default): doctors, slots, bookings   (APPOINTMENTS_DATABASE_URL)
--db gateway:                user accounts, sessions    (GATEWAY_DATABASE_URL; demo accounts are seeded when empty)
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError

from common.config import APPOINTMENTS_DATABASE_URL, GATEWAY_DATABASE_URL
from services.appointments.models import Base as AppointmentsBase, DoctorRow, SlotRow, SpecialtyRow
from services.appointments.store import Store as AppointmentsStore
from services.gateway.models import Base as GatewayBase, SessionRow, UserRow
from services.gateway.store import AuthStore

TARGETS = {
    "appointments": {"url": APPOINTMENTS_DATABASE_URL, "base": AppointmentsBase,
                     "open": lambda url: AppointmentsStore(url, seed=False),
                     "seed": lambda store: store.seed_if_empty(), "tables": (SpecialtyRow, DoctorRow, SlotRow)},
    "gateway": {"url": GATEWAY_DATABASE_URL, "base": GatewayBase,
                "open": lambda url: AuthStore(url),
                "seed": lambda store: bool(store.seed_demo_users()), "tables": (UserRow, SessionRow)},
}


def fail(msg: str) -> int:
    print(f"ERROR: {msg}", file=sys.stderr)
    return 1


def cmd_status(t: dict, name: str) -> int:
    url = make_url(t["url"])
    print(f"[{name}] database: {url.render_as_string(hide_password=True)}")
    try:
        store = t["open"](t["url"])
    except OperationalError as e:
        return fail(f"cannot connect ({type(e.orig).__name__}). Check the URL/credentials; run `create-db` if the database is new.")
    with store.session() as s:
        counts = {m.__tablename__: s.scalar(select(func.count()).select_from(m)) for m in t["tables"]}
    print("rows:", counts)
    if not any(counts.values()):
        print("empty: run `python scripts/db.py init` (the service also seeds an empty database on start)")
    return 0


def cmd_create_db(t: dict, name: str) -> int:
    url = make_url(t["url"])
    if url.get_backend_name() != "postgresql":
        print(f"{url.get_backend_name()} needs no setup: the database file is created automatically.")
        return 0
    db = url.database or ""
    if not re.fullmatch(r"[A-Za-z0-9_]+", db):
        return fail("database name may only contain letters, digits and underscores")
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as c:
            if c.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": db}):
                print(f"database '{db}' already exists on {url.host}:{url.port or 5432}")
            else:
                c.execute(text(f'CREATE DATABASE "{db}"'))
                print(f"created database '{db}'")
    except OperationalError as e:
        return fail(f"cannot connect to PostgreSQL ({type(e.orig).__name__}): check host, user and password "
                    f"({url.render_as_string(hide_password=True)})")
    except Exception as e:  # noqa: BLE001 - e.g. permission denied to create database
        return fail(f"{type(e).__name__}: {str(e).splitlines()[0]}")
    finally:
        admin.dispose()
    return 0


def cmd_init(t: dict, name: str) -> int:
    try:
        store = t["open"](t["url"])
    except OperationalError:
        return fail(f"cannot connect to {make_url(t['url']).render_as_string(hide_password=True)}. Run `create-db` first.")
    print("seeded" if t["seed"](store) else "database already has data: left untouched")
    return 0


def cmd_reset(t: dict, name: str, confirmed: bool) -> int:
    if not confirmed:
        return fail(f"this DROPS every table in [{name}] {make_url(t['url']).render_as_string(hide_password=True)}. "
                    "Re-run with --yes if you are sure.")
    store = t["open"](t["url"])
    t["base"].metadata.drop_all(store.engine)
    t["base"].metadata.create_all(store.engine)
    t["seed"](store)
    print("dropped, recreated and reseeded")
    return 0


def cmd_create_admin(email: str, name: str) -> int:
    import getpass

    from services.gateway import auth

    email = auth.normalize_email(email)
    problem = auth.email_problem(email)
    if problem:
        return fail(problem)
    pw = getpass.getpass("Password: ")
    if pw != getpass.getpass("Repeat password: "):
        return fail("The passwords do not match.")
    problem = auth.password_problem(pw)
    if problem:
        return fail(problem)
    from services.gateway.store import EmailTaken

    store = AuthStore(GATEWAY_DATABASE_URL)
    try:
        store.create_user(email=email, password_hash=auth.hash_password(pw), name=name, role="admin")
    except EmailTaken:
        return fail("An account with that e-mail already exists.")
    print(f"Admin {email} created. Sign in, then set up two-factor at /account (required for admins outside dev).")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["status", "create-db", "init", "reset", "create-admin"])
    ap.add_argument("--email", help="create-admin: the admin's e-mail")
    ap.add_argument("--name", default="Administrator", help="create-admin: display name")
    ap.add_argument("--db", choices=list(TARGETS), default="appointments")
    ap.add_argument("--yes", action="store_true", help="confirm destructive reset")
    args = ap.parse_args()
    if args.command == "create-admin":
        return cmd_create_admin(args.email, args.name) if args.email else fail("create-admin needs --email")
    t = TARGETS[args.db]
    return {"status": lambda: cmd_status(t, args.db), "create-db": lambda: cmd_create_db(t, args.db),
            "init": lambda: cmd_init(t, args.db), "reset": lambda: cmd_reset(t, args.db, args.yes)}[args.command]()


if __name__ == "__main__":
    sys.exit(main())
