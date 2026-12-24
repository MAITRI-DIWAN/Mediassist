"""Start all backend services for local development. Ctrl+C stops them all.
  python scripts/dev.py            # gateway :8000, agent :8001, appointments :8002, records :8003, billing :8004
  python scripts/dev.py --reload   # auto-reload on code changes
Then start the web app:  cd frontend && npm run dev
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from common.config import AGENT_PORT, APPOINTMENTS_PORT, BILLING_PORT, GATEWAY_PORT, RECORDS_PORT  # noqa: E402

SERVICES = [  # start downstream services first, gateway last
    ("appointments", "services.appointments.main:app", APPOINTMENTS_PORT),
    ("records", "services.records.main:app", RECORDS_PORT),
    ("billing", "services.billing.main:app", BILLING_PORT),
    ("agent", "services.agent.main:app", AGENT_PORT),
    ("gateway", "services.gateway.main:app", GATEWAY_PORT),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reload", action="store_true")
    args = ap.parse_args()

    procs = []
    try:
        for name, target, port in SERVICES:
            # Loopback only: the internal services must never be reachable from other machines.
            cmd = [sys.executable, "-m", "uvicorn", target, "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"]
            if args.reload:
                cmd.append("--reload")
            procs.append((name, subprocess.Popen(cmd, cwd=ROOT)))
            print(f"started {name:<13} http://localhost:{port}")
        print("\nAll services running. Gateway (public entry): "
              f"http://localhost:{GATEWAY_PORT}   health: /health (admin: /health/services)   Ctrl+C to stop.")
        reported: set[str] = set()
        while True:
            # One service dying must not take the others down (that is the point of separate services):
            # report it once, keep the rest running, and exit only when none are left.
            for name, p in procs:
                if p.poll() is not None and name not in reported:
                    reported.add(name)
                    print(f"WARNING: {name} exited with code {p.returncode}; the other services keep running.")
            if len(reported) == len(procs):
                return 1
            time.sleep(1)
    except KeyboardInterrupt:
        return 0
    finally:
        for _, p in procs:
            if p.poll() is None:
                p.terminate()
        for _, p in procs:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()


if __name__ == "__main__":
    sys.exit(main())
