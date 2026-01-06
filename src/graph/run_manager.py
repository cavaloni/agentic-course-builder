"""Run manager for managing course builder run lifecycle.

This module provides functionality for:
- Creating and tracking runs
- Updating run state during execution
- Handling run cancellation
- Resuming interrupted runs
"""

import asyncio
import logging
from datetime import datetime
from typing import Optional, Dict, Any
from uuid import uuid4

from ..database.manager import DatabaseManager, get_database_manager
from ..database.models import RunState, RunStatus
from ..schemas.state import CourseBuilderState
from ..config.retry import get_retry_config, RetryConfig

logger = logging.getLogger(__name__)


class RunManager:
    """Manager for course builder run lifecycle.

    This class handles the complete lifecycle of a course builder run,
    from creation to completion, including persistence and resumption.
    """

    def __init__(
        self,
        db_manager: Optional[DatabaseManager] = None,
        retry_config: Optional[RetryConfig] = None,
    ):
        """Initialize the run manager.

        Args:
            db_manager: Database manager instance (created if not provided)
            retry_config: Retry configuration (loaded from env if not provided)
        """
        self.db_manager = db_manager
        self.retry_config = retry_config or get_retry_config()
        self._active_runs: Dict[str, asyncio.Task] = {}

    async def initialize(self):
        """Initialize the run manager and database connection.

        This should be called on application startup.
        """
        if self.db_manager is None:
            self.db_manager = await get_database_manager()
        elif not self.db_manager.engine:
            await self.db_manager.initialize()

        logger.info("Run manager initialized")

    async def close(self):
        """Close the run manager and database connection.

        This should be called on application shutdown.
        """
        # Cancel all active runs
        for run_id, task in self._active_runs.items():
            if not task.done():
                logger.info(f"Cancelling active run: {run_id}")
                task.cancel()

        # Wait for tasks to complete cancellation
        if self._active_runs:
            await asyncio.gather(*self._active_runs.values(), return_exceptions=True)

        self._active_runs.clear()

        # Close database connection
        if self.db_manager:
            await self.db_manager.close()

        logger.info("Run manager closed")

    async def create_run(
        self,
        course_request: dict,
        user_id: Optional[str] = None,
    ) -> RunState:
        """Create a new course builder run.

        Args:
            course_request: Course request data
            user_id: Optional user identifier

        Returns:
            Created RunState

        Raises:
            RuntimeError: If database manager not initialized
        """
        if not self.db_manager:
            raise RuntimeError("RunManager not initialized. Call initialize() first.")

        run_id = str(uuid4())

        run_state = RunState(
            run_id=run_id,
            user_id=user_id,
            status=RunStatus.PENDING,
            course_request=course_request,
        )

        created_state = await self.db_manager.create_run_state(run_state)
        logger.info(f"Created run {run_id} for user {user_id}")

        return created_state

    async def start_run(
        self,
        run_id: str,
        graph_executor: callable,
        initial_state: Optional[CourseBuilderState] = None,
    ) -> str:
        """Start a course builder run.

        Args:
            run_id: Run identifier
            graph_executor: Async callable that executes the graph
            initial_state: Optional initial state (for resumed runs)

        Returns:
            Run ID

        Raises:
            ValueError: If run not found or already running
            RuntimeError: If database manager not initialized
        """
        if not self.db_manager:
            raise RuntimeError("RunManager not initialized. Call initialize() first.")

        # Check if run exists and is in pending state
        run_state = await self.db_manager.get_run_state(run_id)
        if not run_state:
            raise ValueError(f"Run {run_id} not found")

        if run_state.status == RunStatus.RUNNING:
            raise ValueError(f"Run {run_id} is already running")

        # Update status to running
        await self.db_manager.update_run_state(run_id, status=RunStatus.RUNNING)

        # Create async task for the run
        task = asyncio.create_task(
            self._execute_run(run_id, graph_executor, initial_state)
        )
        self._active_runs[run_id] = task

        logger.info(f"Started run {run_id}")

        return run_id

    async def _execute_run(
        self,
        run_id: str,
        graph_executor: callable,
        initial_state: Optional[CourseBuilderState] = None,
    ):
        """Execute the graph for a run.

        Args:
            run_id: Run identifier
            graph_executor: Async callable that executes the graph
            initial_state: Optional initial state
        """
        try:
            logger.info(f"Executing run {run_id}")

            # Execute the graph
            result = await asyncio.wait_for(
                graph_executor(initial_state),
                timeout=self.retry_config.graph_timeout_seconds,
            )

            # Update run with final state
            state_dict = result.model_dump() if hasattr(result, "model_dump") else result

            await self.db_manager.update_run_state(
                run_id,
                status=RunStatus.COMPLETED,
                state_data=state_dict,
                total_tokens_used=state_dict.get("total_llm_tokens", 0),
            )

            logger.info(f"Run {run_id} completed successfully")

        except asyncio.TimeoutError:
            error_message = f"Run exceeded timeout of {self.retry_config.graph_timeout_seconds} seconds"
            logger.error(f"Run {run_id} timed out")

            await self.db_manager.update_run_state(
                run_id,
                status=RunStatus.FAILED,
                error_message=error_message,
                error_details={"error_type": "timeout"},
            )

        except asyncio.CancelledError:
            logger.info(f"Run {run_id} was cancelled")

            await self.db_manager.update_run_state(
                run_id,
                status=RunStatus.CANCELLED,
                error_message="Run was cancelled by user",
            )

        except Exception as e:
            error_message = f"Run failed with error: {str(e)}"
            logger.error(f"Run {run_id} failed: {e}", exc_info=True)

            await self.db_manager.update_run_state(
                run_id,
                status=RunStatus.FAILED,
                error_message=error_message,
                error_details={
                    "error_type": type(e).__name__,
                    "error_message": str(e),
                },
            )

        finally:
            # Remove from active runs
            self._active_runs.pop(run_id, None)

    async def cancel_run(self, run_id: str) -> bool:
        """Cancel a running run.

        Args:
            run_id: Run identifier

        Returns:
            True if cancelled, False otherwise

        Raises:
            RuntimeError: If database manager not initialized
        """
        if not self.db_manager:
            raise RuntimeError("RunManager not initialized. Call initialize() first.")

        # Check if run is running
        run_state = await self.db_manager.get_run_state(run_id)
        if not run_state:
            logger.warning(f"Cannot cancel non-existent run {run_id}")
            return False

        if run_state.status != RunStatus.RUNNING:
            logger.warning(f"Run {run_id} is not running (status: {run_state.status})")
            return False

        # Cancel the task
        task = self._active_runs.get(run_id)
        if task:
            task.cancel()
            logger.info(f"Cancelled task for run {run_id}")

        # Update database status
        await self.db_manager.update_run_state(
            run_id,
            status=RunStatus.CANCELLED,
            error_message="Run cancelled by user",
        )

        logger.info(f"Cancelled run {run_id}")
        return True

    async def get_run_state(self, run_id: str) -> Optional[RunState]:
        """Get the current state of a run.

        Args:
            run_id: Run identifier

        Returns:
            Current RunState or None if not found

        Raises:
            RuntimeError: If database manager not initialized
        """
        if not self.db_manager:
            raise RuntimeError("RunManager not initialized. Call initialize() first.")

        return await self.db_manager.get_run_state(run_id)

    async def update_run_progress(
        self,
        run_id: str,
        state: CourseBuilderState,
        checkpoint_id: Optional[str] = None,
    ):
        """Update run progress during execution.

        Args:
            run_id: Run identifier
            state: Current course builder state
            checkpoint_id: Optional checkpoint reference

        Raises:
            RuntimeError: If database manager not initialized
        """
        if not self.db_manager:
            raise RuntimeError("RunManager not initialized. Call initialize() first.")

        state_dict = state.model_dump() if hasattr(state, "model_dump") else state

        await self.db_manager.update_run_state(
            run_id,
            state_data=state_dict,
            checkpoint_id=checkpoint_id,
            total_tokens_used=state_dict.get("total_llm_tokens", 0),
            total_llm_calls=state_dict.get("total_llm_calls", 0),
            nodes_executed=state_dict.get("nodes_executed", 0),
        )

    async def resume_run(self, run_id: str) -> Optional[RunState]:
        """Resume a previously failed or cancelled run.

        Args:
            run_id: Run identifier

        Returns:
            Updated RunState if resumable, None otherwise

        Raises:
            RuntimeError: If database manager not initialized
        """
        if not self.db_manager:
            raise RuntimeError("RunManager not initialized. Call initialize() first.")

        run_state = await self.db_manager.get_run_state(run_id)
        if not run_state:
            logger.warning(f"Cannot resume non-existent run {run_id}")
            return None

        # Only allow resuming failed or cancelled runs with state data
        if run_state.status not in [RunStatus.FAILED, RunStatus.CANCELLED]:
            logger.warning(f"Run {run_id} is not in a resumable state (status: {run_state.status})")
            return None

        if not run_state.state_data:
            logger.warning(f"Run {run_id} has no state data to resume from")
            return None

        # Reset to pending
        updated_state = await self.db_manager.update_run_state(
            run_id,
            status=RunStatus.PENDING,
            error_message=None,  # Clear previous error
        )

        logger.info(f"Run {run_id} is ready to be resumed")
        return updated_state

    async def list_runs(
        self,
        user_id: Optional[str] = None,
        status: Optional[RunStatus] = None,
        limit: int = 100,
    ) -> list[RunState]:
        """List runs with optional filters.

        Args:
            user_id: Filter by user ID (optional)
            status: Filter by status (optional)
            limit: Maximum number of results

        Returns:
            List of RunState objects

        Raises:
            RuntimeError: If database manager not initialized
        """
        if not self.db_manager:
            raise RuntimeError("RunManager not initialized. Call initialize() first.")

        return await self.db_manager.list_run_states(
            user_id=user_id,
            status=status,
            limit=limit,
        )

    async def cleanup_old_runs(self, days: int = 30) -> int:
        """Delete old completed runs.

        Args:
            days: Number of days to keep runs

        Returns:
            Number of runs deleted

        Raises:
            RuntimeError: If database manager not initialized
        """
        if not self.db_manager:
            raise RuntimeError("RunManager not initialized. Call initialize() first.")

        return await self.db_manager.cleanup_old_runs(days=days)

    def get_active_run_count(self) -> int:
        """Get the number of currently active runs.

        Returns:
            Number of active runs
        """
        return len(self._active_runs)


# Singleton instance for application use
_global_run_manager: Optional[RunManager] = None


async def get_run_manager() -> RunManager:
    """Get or create the global run manager instance.

    Returns:
        RunManager instance
    """
    global _global_run_manager

    if _global_run_manager is None:
        _global_run_manager = RunManager()
        await _global_run_manager.initialize()

    return _global_run_manager


async def close_run_manager():
    """Close the global run manager.

    This should be called on application shutdown.
    """
    global _global_run_manager

    if _global_run_manager:
        await _global_run_manager.close()
        _global_run_manager = None
