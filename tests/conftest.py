"""Test-suite wide setup."""
import os

os.environ.setdefault("MEDIASSIST_ENV", "dev")  # tests use plain-http test clients, so the Secure cookie flag must be off

from services.gateway import auth  # noqa: E402

auth.use_cheap_hashing()  # minimal argon2 cost: tests create many accounts; production cost is untouched elsewhere
