---
name: add-agent
description: Use when creating a new specialist agent for MediAssist (triage, scheduling, records, billing, etc.). Gives the agent file layout, contract, and checklist.
---

# Add a MediAssist agent

## Contract
Every agent lives in `services/agent/agents/<name>.py` and subclasses `BaseAgent` (`services/agent/core/base_agent.py`):
- `name: str`, `description: str` (used by orchestrator for routing)
- `system_prompt: str`
- `tools: list[ToolSpec]` (optional)
- `run(state: AgentState) -> AgentResult`

## Steps
1. Write system prompt: role, scope, what it must NOT do (no diagnosis, no prescribing).
2. Define output as a Pydantic model; force structured output via tool-use.
3. Run red-flag check (`services/agent/core/safety.py`) BEFORE any LLM call when input is patient free text.
4. Inject the LLM client via constructor so tests can pass a fake.
5. Log every run through `common/audit.py`.
6. Register the agent in `services/agent/bot.py`.
7. Add tests in `tests/agent/test_<name>.py` and eval cases in `evals/<name>.jsonl` (see `agent-eval` skill).

## Checklist
- [ ] No PHI in logs
- [ ] Write actions need user confirmation
- [ ] Fake-LLM unit test passes without API key
- [ ] Safety rules from `safety-rules` skill respected
