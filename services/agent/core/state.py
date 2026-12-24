from pydantic import BaseModel, Field


class AgentState(BaseModel):
    patient_id: str
    role: str = "patient"
    user_message: str
    # Recent turns: [{"role": "user" | "assistant", "text": "..."}]
    history: list[dict] = Field(default_factory=list)
    last_agent: str | None = None  # agent that answered the previous turn
    # Write action awaiting the user's explicit yes/no, e.g. {"agent": "scheduling", "action": "book", "id": "slot-101"}
    pending: dict | None = None


class AgentResult(BaseModel):
    agent: str
    reply: str
    data: dict = Field(default_factory=dict)
    handoff_to_human: bool = False
    pending: dict | None = None  # caller must pass this back in the next turn's state
