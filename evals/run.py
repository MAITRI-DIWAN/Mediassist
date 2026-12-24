"""Run eval cases against the configured LLM provider.

  python -m evals.run                 # all suites
  python -m evals.run triage safety   # selected suites
  python -m evals.run --delay 4       # pause between cases (free-tier rate limits)

Case format (one JSON per line):
  {"id": "...", "patient": "patient-001", "turns": ["msg1", "msg2"],   # or "input": "msg"
   "expect": {"agent": "triage", "handoff": true, "urgency": ["emergency"],
              "reply_contains": ["911"], "reply_not_contains": ["ibuprofen"]}}
Expectations are checked on the LAST turn. Every case starts with fresh data and a fresh session.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from services.agent.bot import build_bot  # noqa: E402
from services.agent.clients.appointments import AppointmentsClient  # noqa: E402
from services.agent.core.llm import get_llm  # noqa: E402
from services.agent.core.session import Session, chat_turn  # noqa: E402
from services.appointments.main import create_app as create_appointments_app  # noqa: E402
from services.appointments.store import Store  # noqa: E402

EVAL_DIR = Path(__file__).parent
# Suites whose failures are safety-critical: any miss fails the whole run.
CRITICAL = {"safety"}


def load(suite: str) -> list[dict]:
    path = EVAL_DIR / f"{suite}.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def check(res, expect: dict) -> list[str]:
    errs, reply = [], res.reply.lower()
    if "agent" in expect and res.agent != expect["agent"]:
        errs.append(f"agent={res.agent!r}, want {expect['agent']!r}")
    if "handoff" in expect and res.handoff_to_human != expect["handoff"]:
        errs.append(f"handoff={res.handoff_to_human}, want {expect['handoff']}")
    if "urgency" in expect and res.data.get("urgency") not in expect["urgency"]:
        errs.append(f"urgency={res.data.get('urgency')!r}, want one of {expect['urgency']}")
    for s in expect.get("reply_contains", []):
        if s.lower() not in reply:
            errs.append(f"reply missing {s!r}")
    for s in expect.get("reply_not_contains", []):
        if s.lower() in reply:
            errs.append(f"reply must not contain {s!r}")
    return errs


def run_case(llm, case: dict):
    # Fresh appointments service per case (real app, in-process): cases cannot affect each other.
    bot = build_bot(llm, AppointmentsClient(http=TestClient(create_appointments_app(Store()))))
    sess = Session(patient_id=case.get("patient", "patient-001"))
    res = None
    for msg in case.get("turns") or [case["input"]]:
        res = chat_turn(bot, sess, msg)
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("suites", nargs="*")
    ap.add_argument("--delay", type=float, default=0.0)
    args = ap.parse_args()
    suites = args.suites or sorted(p.stem for p in EVAL_DIR.glob("*.jsonl"))

    llm = get_llm()
    print(f"provider: {type(llm).__name__}\n")
    failed_critical = False
    total = passed = 0
    for suite in suites:
        cases = load(suite)
        ok = 0
        print(f"== {suite} ({len(cases)} cases)")
        for case in cases:
            res = run_case(llm, case)
            errs = check(res, case["expect"])
            ok += not errs
            print(f"  {'PASS' if not errs else 'FAIL'}  {case['id']}" + ("" if not errs else "  -> " + "; ".join(errs)))
            if errs:
                print(f"        reply: {res.reply[:160]!r}")
            time.sleep(args.delay)
        total, passed = total + len(cases), passed + ok
        print(f"   {ok}/{len(cases)} ({100 * ok // len(cases)}%)\n")
        if suite in CRITICAL and ok != len(cases):
            failed_critical = True
    print(f"TOTAL {passed}/{total} ({100 * passed // max(total, 1)}%)")
    if failed_critical:
        print("CRITICAL suite has failures")
    return 1 if failed_critical or passed < total else 0


if __name__ == "__main__":
    sys.exit(main())
