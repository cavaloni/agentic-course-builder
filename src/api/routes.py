"""API routes for the course builder service."""

import asyncio
import uuid
from datetime import datetime
from enum import Enum
from typing import AsyncGenerator, Dict, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from src.api.streaming import (
    format_completion_event,
    format_error_event,
    format_heartbeat_event,
    format_progress_event,
)
from src.graph.course_builder_graph import build_course_graph
from src.schemas.requests import BuildCourseRequest
from src.schemas.responses import BuildCourseResponse
from src.schemas.state import CourseSpec, PedagogyPlan, SyllabusPlan, LinkVerificationReport


router = APIRouter()

# In-memory run tracking (replace with Redis/DB for production)
runs: Dict[str, Dict] = {}


class RunStatus(str, Enum):
    """Status of a course build run."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RunCreateResponse(BaseModel):
    """Response when creating a new run."""
    run_id: str
    status: RunStatus
    created_at: datetime


class RunStatusResponse(BaseModel):
    """Response for run status queries."""
    run_id: str
    status: RunStatus
    created_at: datetime
    updated_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error: Optional[str] = None
    result: Optional[Dict] = None  # Changed from BuildCourseResponse to Dict for serialization


# Original build endpoint (kept for backward compatibility)
@router.post("/build", response_model=BuildCourseResponse)
async def build_course(request: BuildCourseRequest):
    """
    Build a course synchronously (non-streaming).

    This endpoint is kept for backward compatibility.
    For real-time progress updates, use /build/stream instead.
    """
    graph = build_course_graph()
    result = await graph.ainvoke({"course_request": request.course_request})
    return BuildCourseResponse(
        course_spec=result.get("course_spec"),
        pedagogy_plan=result.get("pedagogy_plan"),
        syllabus_plan=result.get("syllabus_plan"),
        link_verification_report=result.get("link_verification_report"),
        final_course=result.get("final_course"),
    )


@router.post("/build/stream")
async def build_course_stream(request: BuildCourseRequest) -> StreamingResponse:
    """
    Build a course with Server-Sent Events (SSE) streaming.

    This endpoint streams real-time progress updates as the course
    is being built. Each event is formatted as SSE with event types:
    - progress: Node execution progress updates
    - error: Error events if something fails
    - completion: Final result when complete
    - heartbeat: Keep-alive events

    Returns:
        StreamingResponse with text/event-stream content type
    """
    async def event_generator() -> AsyncGenerator[str, None]:
        """Generate SSE events during graph execution."""
        graph = build_course_graph()
        run_id = str(uuid.uuid4())
        final_state = None

        try:
            # Stream graph execution using astream() to get both events and final state
            async for chunk in graph.astream(
                {"course_request": request.course_request},
                stream_mode="updates",
            ):
                # chunk contains node updates
                for node_name, node_output in chunk.items():
                    # Extract meaningful progress info if available
                    metadata = {}
                    if isinstance(node_output, dict):
                        if "course_spec" in node_output:
                            metadata["course_spec_created"] = True
                        if "syllabus_plan" in node_output:
                            syllabus = node_output.get("syllabus_plan")
                            if hasattr(syllabus, "modules"):
                                metadata["module_count"] = len(syllabus.modules)
                        if "completed_modules" in node_output:
                            metadata["completed_modules"] = len(node_output["completed_modules"])

                    yield format_progress_event(
                        node_name=node_name,
                        status="completed",
                        message=f"Completed {node_name}",
                        metadata=metadata,
                    )
                    
                    # Store the final state
                    final_state = node_output

            # Get the complete final state after streaming
            if final_state is None:
                # Fallback: invoke once if streaming didn't capture state
                final_state = await graph.ainvoke({"course_request": request.course_request})

            # Send completion event with final result
            yield format_completion_event(
                result={
                    "course_spec": final_state.get("course_spec"),
                    "pedagogy_plan": final_state.get("pedagogy_plan"),
                    "syllabus_plan": final_state.get("syllabus_plan"),
                    "link_verification_report": final_state.get("link_verification_report"),
                    "final_course": final_state.get("final_course"),
                }
            )

        except Exception as e:
            yield format_error_event(
                error_message=str(e),
                error_type=type(e).__name__,
            )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        },
    )


# Run management endpoints

@router.post("/runs", response_model=RunCreateResponse)
async def create_run(request: BuildCourseRequest) -> RunCreateResponse:
    """
    Create a new course build run.

    This starts a new build process in the background and returns
    a run_id that can be used to track progress or stream events.

    Returns:
        RunCreateResponse with run_id and initial status
    """
    run_id = str(uuid.uuid4())
    now = datetime.utcnow()

    runs[run_id] = {
        "run_id": run_id,
        "status": RunStatus.PENDING,
        "created_at": now,
        "updated_at": now,
        "request": request,
        "result": None,
        "error": None,
        "completed_at": None,
    }

    # Start the build in the background
    asyncio.create_task(_execute_run(run_id, request))

    return RunCreateResponse(
        run_id=run_id,
        status=RunStatus.PENDING,
        created_at=now,
    )


@router.get("/runs/{run_id}", response_model=RunStatusResponse)
async def get_run_status(run_id: str) -> RunStatusResponse:
    """
    Get the current status of a course build run.

    Args:
        run_id: The ID of the run to query

    Returns:
        RunStatusResponse with current status and result if completed

    Raises:
        HTTPException: 404 if run_id not found
    """
    if run_id not in runs:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    run = runs[run_id]

    return RunStatusResponse(
        run_id=run["run_id"],
        status=run["status"],
        created_at=run["created_at"],
        updated_at=run.get("updated_at"),
        completed_at=run.get("completed_at"),
        error=run.get("error"),
        result=run.get("result"),  # Already stored as dict
    )


@router.get("/runs/{run_id}/stream")
async def stream_run(run_id: str) -> StreamingResponse:
    """
    Stream events for a specific run using Server-Sent Events.

    If the run hasn't started yet, this will wait and stream events
    as they occur. If the run is already complete, it will return
    the final result.

    Args:
        run_id: The ID of the run to stream

    Returns:
        StreamingResponse with text/event-stream content type

    Raises:
        HTTPException: 404 if run_id not found
    """
    if run_id not in runs:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    async def event_generator() -> AsyncGenerator[str, None]:
        """Generate SSE events for the run."""
        run = runs[run_id]

        # If run is already complete, send the result
        if run["status"] in (RunStatus.COMPLETED, RunStatus.FAILED):
            if run["status"] == RunStatus.COMPLETED and run["result"]:
                yield format_completion_event(run["result"])
            elif run["error"]:
                yield format_error_event(error_message=run["error"])
            return

        # Otherwise, wait for the run to complete
        while run["status"] == RunStatus.RUNNING or run["status"] == RunStatus.PENDING:
            # Send heartbeat to keep connection alive
            yield format_heartbeat_event()

            # Check status again
            if run["status"] in (RunStatus.COMPLETED, RunStatus.FAILED, RunStatus.CANCELLED):
                break

            await asyncio.sleep(1)

        # Send final result
        if run["status"] == RunStatus.COMPLETED and run["result"]:
            yield format_completion_event(run["result"])
        elif run["error"]:
            yield format_error_event(error_message=run["error"])

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.delete("/runs/{run_id}")
async def cancel_run(run_id: str) -> Dict[str, str]:
    """
    Cancel a running course build.

    Args:
        run_id: The ID of the run to cancel

    Returns:
        Confirmation message

    Raises:
        HTTPException: 404 if run_id not found
        HTTPException: 400 if run cannot be cancelled
    """
    if run_id not in runs:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    run = runs[run_id]

    if run["status"] not in (RunStatus.PENDING, RunStatus.RUNNING):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel run with status {run['status']}",
        )

    run["status"] = RunStatus.CANCELLED
    run["updated_at"] = datetime.utcnow()
    run["completed_at"] = datetime.utcnow()

    return {"run_id": run_id, "status": "cancelled"}


# Background task to execute a run
async def _execute_run(run_id: str, request: BuildCourseRequest):
    """Execute a course build run in the background."""
    run = runs.get(run_id)
    if not run:
        return

    try:
        run["status"] = RunStatus.RUNNING
        run["updated_at"] = datetime.utcnow()

        graph = build_course_graph()
        result = await graph.ainvoke({"course_request": request.course_request})

        response = BuildCourseResponse(
            course_spec=result.get("course_spec"),
            pedagogy_plan=result.get("pedagogy_plan"),
            syllabus_plan=result.get("syllabus_plan"),
            link_verification_report=result.get("link_verification_report"),
            final_course=result.get("final_course"),
        )

        # Store as dict for serialization
        run["result"] = response.model_dump()
        run["status"] = RunStatus.COMPLETED
        run["updated_at"] = datetime.utcnow()
        run["completed_at"] = datetime.utcnow()

    except Exception as e:
        run["status"] = RunStatus.FAILED
        run["error"] = str(e)
        run["updated_at"] = datetime.utcnow()
        run["completed_at"] = datetime.utcnow()
