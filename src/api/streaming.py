"""SSE (Server-Sent Events) streaming utilities for API responses."""

import json
from typing import Any, Dict, Optional
from datetime import datetime


def format_sse_event(data: Dict[str, Any], event_type: str = "message") -> str:
    """
    Format a dictionary as an SSE event.

    Args:
        data: The event data to send
        event_type: The SSE event type (default: "message")

    Returns:
        A properly formatted SSE event string
    """
    return f"event: {event_type}\ndata: {json.dumps(data)}\n\n"


def format_progress_event(
    node_name: str,
    status: str,
    message: Optional[str] = None,
    progress: Optional[float] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Format a progress update event for streaming.

    Args:
        node_name: The name of the current graph node
        status: Current status (e.g., "started", "in_progress", "completed", "error")
        message: Optional status message
        progress: Optional progress value (0.0 to 1.0)
        metadata: Optional additional metadata

    Returns:
        A formatted SSE event string
    """
    data = {
        "node": node_name,
        "status": status,
        "timestamp": datetime.utcnow().isoformat(),
    }

    if message:
        data["message"] = message
    if progress is not None:
        data["progress"] = progress
    if metadata:
        data["metadata"] = metadata

    return format_sse_event(data, event_type="progress")


def format_error_event(
    error_message: str,
    node_name: Optional[str] = None,
    error_type: Optional[str] = None,
) -> str:
    """
    Format an error event for streaming.

    Args:
        error_message: The error message
        node_name: Optional node where the error occurred
        error_type: Optional error type/class

    Returns:
        A formatted SSE event string
    """
    data = {
        "error": error_message,
        "timestamp": datetime.utcnow().isoformat(),
    }

    if node_name:
        data["node"] = node_name
    if error_type:
        data["error_type"] = error_type

    return format_sse_event(data, event_type="error")


def format_completion_event(result: Dict[str, Any]) -> str:
    """
    Format a completion event when the graph finishes successfully.

    Args:
        result: The final result from the graph execution

    Returns:
        A formatted SSE event string
    """
    data = {
        "status": "completed",
        "timestamp": datetime.utcnow().isoformat(),
        "result": result,
    }

    return format_sse_event(data, event_type="completion")


def format_heartbeat_event() -> str:
    """
    Format a heartbeat event to keep the SSE connection alive.

    Returns:
        A formatted SSE event string
    """
    data = {
        "timestamp": datetime.utcnow().isoformat(),
    }

    return format_sse_event(data, event_type="heartbeat")
