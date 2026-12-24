from abc import ABC, abstractmethod

from services.agent.core.llm import LLMClient
from services.agent.core.state import AgentResult, AgentState


class BaseAgent(ABC):
    name: str
    description: str
    system_prompt: str

    def __init__(self, llm: LLMClient):
        self.llm = llm

    @abstractmethod
    def run(self, state: AgentState) -> AgentResult: ...
