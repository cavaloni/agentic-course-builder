from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel


class NodeExecutionEvent(BaseModel):
    event_type: Literal["node_start", "node_complete", "node_error"]
    timestamp: datetime
    node_name: str
    run_id: str

    duration_ms: Optional[int] = None

    input_state_keys: list[str]
    output_state_keys: list[str]

    error_type: Optional[str] = None
    error_message: Optional[str] = None


class ToolCallEvent(BaseModel):
    event_type: Literal["tool_call"]
    timestamp: datetime
    node_name: str
    run_id: str

    tool_name: str
    tool_args: dict[str, Any]

    success: bool
    response_summary: str
    duration_ms: int

    tokens_used: Optional[int] = None


class VerificationEvent(BaseModel):
    event_type: Literal["verification"]
    timestamp: datetime
    run_id: str

    verification_type: str
    items_checked: int
    items_passed: int
    items_failed: int

    failure_details: list[dict[str, Any]]


class CheckpointEvent(BaseModel):
    event_type: Literal["checkpoint"]
    timestamp: datetime
    run_id: str

    checkpoint_id: str
    node_name: str
    state_size_bytes: int
