"""Interactive CLI (standalone: runs the appointments service in-process, no servers needed).
  python scripts/chat.py [patient-id]     provider comes from MEDIASSIST_PROVIDER
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient

from services.agent.bot import build_bot
from services.agent.clients.appointments import AppointmentsClient
from services.agent.core.session import Session, chat_turn
from services.appointments.main import create_app as create_appointments_app

patient_id = sys.argv[1] if len(sys.argv) > 1 else "patient-001"
bot = build_bot(appointments=AppointmentsClient(http=TestClient(create_appointments_app())))
sess = Session(patient_id=patient_id)
print(f"MediAssist as {patient_id} (type 'quit' to exit)")
while True:
    try:
        msg = input("\nyou> ").strip()
    except (EOFError, KeyboardInterrupt):
        break
    if msg.lower() in {"quit", "exit"}:
        break
    if not msg:
        continue
    res = chat_turn(bot, sess, msg)
    tag = f"[{res.agent}{' | HUMAN HANDOFF' if res.handoff_to_human else ''}]"
    print(f"\n{tag}\n{res.reply}")
