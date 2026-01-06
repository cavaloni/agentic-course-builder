"""Example integration of persistence and reliability features.

This example demonstrates how to use the run manager and checkpointer
in a FastAPI application.
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel

from src.graph import get_run_manager, close_run_manager, get_checkpointer
from src.database.models import RunStatus
from src.schemas.state import CourseRequest, AudienceLevel, CourseConstraints
from src.graph.course_builder_graph import create_graph

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Pydantic models for API
class CreateRunRequest(BaseModel):
    topic: str
    target_audience: str
    goals: list[str]
    total_duration_weeks: int = 4
    hours_per_week: float = 10
    user_id: Optional[str] = None


class RunResponse(BaseModel):
    run_id: str
    status: str
    created_at: str
    message: str


# Global run manager
run_manager = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager.

    Initializes the run manager on startup and closes it on shutdown.
    """
    global run_manager

    # Startup
    logger.info("Starting application...")
    run_manager = await get_run_manager()
    logger.info("Run manager initialized")

    yield

    # Shutdown
    logger.info("Shutting down application...")
    await close_run_manager()
    logger.info("Run manager closed")


# Create FastAPI app
app = FastAPI(
    title="Agentic Course Builder",
    description="Course builder with persistence and reliability",
    version="0.1.0",
    lifespan=lifespan,
)


async def execute_course_builder(run_id: str, course_request: dict):
    """Execute the course builder graph.

    This function runs in the background and updates the run state.

    Args:
        run_id: Run identifier
        course_request: Course request data
    """
    try:
        logger.info(f"Starting course builder for run {run_id}")

        # Create the graph with checkpointer
        checkpointer = get_checkpointer()
        graph = create_graph(checkpointer=checkpointer)

        # Create initial state
        from src.schemas.state import CourseRequest as CR, CourseBuilderState

        course_req = CR(**course_request)
        initial_state = CourseBuilderState(course_request=course_req)

        # Define the graph executor
        async def graph_executor(state):
            return await graph.ainvoke(
                state,
                config={"configurable": {"thread_id": run_id}},
            )

        # Start the run
        await run_manager.start_run(run_id, graph_executor, initial_state)

        logger.info(f"Course builder completed for run {run_id}")

    except Exception as e:
        logger.error(f"Course builder failed for run {run_id}: {e}")
        await run_manager.update_run_progress(
            run_id,
            initial_state,
            error_message=str(e),
        )


@app.post("/runs", response_model=RunResponse)
async def create_run(request: CreateRunRequest, background_tasks: BackgroundTasks):
    """Create a new course builder run.

    Args:
        request: Run creation request
        background_tasks: FastAPI background tasks

    Returns:
        Run response with run_id
    """
    try:
        # Prepare course request
        course_request = {
            "topic": request.topic,
            "target_audience": AudienceLevel(request.target_audience),
            "goals": request.goals,
            "constraints": CourseConstraints(
                total_duration_weeks=request.total_duration_weeks,
                hours_per_week=request.hours_per_week,
                format="self_paced",
                requires_projects=True,
                requires_assessments=True,
            ),
        }

        # Create run
        run_state = await run_manager.create_run(course_request, request.user_id)

        # Start background execution
        background_tasks.add_task(execute_course_builder, run_state.run_id, course_request)

        return RunResponse(
            run_id=run_state.run_id,
            status=run_state.status.value,
            created_at=run_state.created_at.isoformat(),
            message="Run created successfully",
        )

    except Exception as e:
        logger.error(f"Failed to create run: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/runs/{run_id}")
async def get_run(run_id: str):
    """Get the current state of a run.

    Args:
        run_id: Run identifier

    Returns:
        Current run state
    """
    try:
        run_state = await run_manager.get_run_state(run_id)

        if not run_state:
            raise HTTPException(status_code=404, detail="Run not found")

        return {
            "run_id": run_state.run_id,
            "status": run_state.status.value,
            "user_id": run_state.user_id,
            "created_at": run_state.created_at.isoformat(),
            "updated_at": run_state.updated_at.isoformat(),
            "started_at": run_state.started_at.isoformat() if run_state.started_at else None,
            "completed_at": run_state.completed_at.isoformat() if run_state.completed_at else None,
            "total_tokens_used": run_state.total_tokens_used,
            "total_llm_calls": run_state.total_llm_calls,
            "nodes_executed": run_state.nodes_executed,
            "error_message": run_state.error_message,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get run {run_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/runs/{run_id}/cancel")
async def cancel_run(run_id: str):
    """Cancel a running run.

    Args:
        run_id: Run identifier

    Returns:
        Cancellation result
    """
    try:
        success = await run_manager.cancel_run(run_id)

        if not success:
            raise HTTPException(status_code=400, detail="Run cannot be cancelled")

        return {"run_id": run_id, "status": "cancelled", "message": "Run cancelled successfully"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to cancel run {run_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/runs/{run_id}/resume")
async def resume_run(run_id: str, background_tasks: BackgroundTasks):
    """Resume a failed or cancelled run.

    Args:
        run_id: Run identifier
        background_tasks: FastAPI background tasks

    Returns:
        Resumption result
    """
    try:
        # Get the current run state
        run_state = await run_manager.get_run_state(run_id)

        if not run_state:
            raise HTTPException(status_code=404, detail="Run not found")

        # Resume the run
        resumed_state = await run_manager.resume_run(run_id)

        if not resumed_state:
            raise HTTPException(
                status_code=400,
                detail="Run cannot be resumed (may not have state data)"
            )

        # Restart background execution
        if run_state.course_request:
            background_tasks.add_task(
                execute_course_builder,
                run_id,
                run_state.course_request,
            )

        return {
            "run_id": run_id,
            "status": "pending",
            "message": "Run resumed successfully",
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to resume run {run_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/runs")
async def list_runs(
    user_id: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 100,
):
    """List runs with optional filters.

    Args:
        user_id: Filter by user ID (optional)
        status: Filter by status (optional)
        limit: Maximum number of results

    Returns:
        List of runs
    """
    try:
        # Parse status if provided
        run_status = RunStatus(status) if status else None

        runs = await run_manager.list_runs(
            user_id=user_id,
            status=run_status,
            limit=limit,
        )

        return {
            "runs": [
                {
                    "run_id": run.run_id,
                    "status": run.status.value,
                    "user_id": run.user_id,
                    "created_at": run.created_at.isoformat(),
                    "updated_at": run.updated_at.isoformat(),
                    "total_tokens_used": run.total_tokens_used,
                }
                for run in runs
            ],
            "count": len(runs),
        }

    except Exception as e:
        logger.error(f"Failed to list runs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health_check():
    """Health check endpoint.

    Returns:
        Health status
    """
    active_runs = run_manager.get_active_run_count() if run_manager else 0

    return {
        "status": "healthy",
        "active_runs": active_runs,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
