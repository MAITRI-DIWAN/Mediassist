"""Single place that wires the agents together."""
from services.agent.agents.billing import BillingAgent
from services.agent.agents.doctor_matching import DoctorMatchingAgent
from services.agent.agents.orchestrator import Orchestrator
from services.agent.agents.records import RecordsAgent
from services.agent.agents.scheduling import SchedulingAgent
from services.agent.agents.triage import TriageAgent
from services.agent.clients.appointments import AppointmentsClient
from services.agent.clients.billing import BillingClient
from services.agent.clients.records import RecordsClient
from services.agent.core.llm import LLMClient, get_llm


def build_bot(llm: LLMClient | None = None, appointments: AppointmentsClient | None = None,
              records: RecordsClient | None = None, billing: BillingClient | None = None) -> Orchestrator:
    llm = llm or get_llm()
    appointments = appointments or AppointmentsClient()
    return Orchestrator(llm, {
        "triage": TriageAgent(llm, appointments),
        "doctor_matching": DoctorMatchingAgent(llm, appointments),
        "scheduling": SchedulingAgent(llm, appointments),
        "records": RecordsAgent(llm, records or RecordsClient()),
        "billing": BillingAgent(llm, billing or BillingClient()),
    })
