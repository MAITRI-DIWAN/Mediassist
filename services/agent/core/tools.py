from dataclasses import dataclass


class ToolError(Exception):
    """Safe-to-show error. Never include PHI or internals."""


@dataclass(frozen=True)
class ToolContext:
    patient_id: str  # always from the authenticated session, never from the model
    role: str = "patient"
