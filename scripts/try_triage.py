"""Manual smoke test: python scripts/try_triage.py "my message" """
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services.agent.agents.triage import TriageAgent
from services.agent.core.llm import get_llm
from services.agent.core.state import AgentState

msg = " ".join(sys.argv[1:]) or "I have had a mild sore throat and runny nose for two days"
res = TriageAgent(get_llm()).run(AgentState(patient_id="patient-001", user_message=msg))
print("handoff:", res.handoff_to_human)
print("data:", res.data)
print("\n" + res.reply)
