"""Database manager for run state operations."""

import logging
from datetime import datetime
from typing import Optional, List
from contextlib import asynccontextmanager

from sqlalchemy import select, update, desc
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from .models import Base, RunStateModel, RunState, RunStatus, get_database_url

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manager for database operations related to run states.

    Provides async methods for creating, updating, and querying run states
    with proper connection pooling and error handling.
    """

    def __init__(self, database_url: Optional[str] = None, pool_size: int = 10, max_overflow: int = 20):
        """Initialize the database manager.

        Args:
            database_url: Database connection URL (defaults to DATABASE_URL env var)
            pool_size: Connection pool size
            max_overflow: Maximum overflow connections
        """
        self.database_url = database_url or get_database_url()
        self.engine: Optional[AsyncEngine] = None
        self.session_factory = None

        # Connection pool settings
        self.pool_size = pool_size
        self.max_overflow = max_overflow

    async def initialize(self):
        """Initialize the database engine and create tables.

        This should be called on application startup.
        """
        try:
            from sqlalchemy.ext.asyncio import create_async_engine

            logger.info(f"Initializing database connection to {self.database_url}")

            self.engine = create_async_engine(
                self.database_url,
                pool_size=self.pool_size,
                max_overflow=self.max_overflow,
                pool_pre_ping=True,  # Verify connections before using
                echo=False,  # Set to True for SQL query logging
            )

            self.session_factory = async_sessionmaker(
                bind=self.engine,
                class_=AsyncSession,
                expire_on_commit=False,
            )

            # Create tables
            await self.create_tables()

            logger.info("Database initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            raise

    async def close(self):
        """Close the database connection.

        This should be called on application shutdown.
        """
        if self.engine:
            await self.engine.dispose()
            logger.info("Database connection closed")

    async def create_tables(self):
        """Create all database tables.

        Uses SQLAlchemy's create_all with checkfirst=True to avoid
        errors if tables already exist.
        """
        try:
            async with self.engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
                logger.info("Database tables created/verified")
        except Exception as e:
            logger.error(f"Failed to create database tables: {e}")
            raise

    @asynccontextmanager
    async def get_session(self):
        """Get a database session context manager.

        Yields:
            AsyncSession: Database session

        Example:
            async with db_manager.get_session() as session:
                # Use session here
        """
        if not self.session_factory:
            raise RuntimeError("DatabaseManager not initialized. Call initialize() first.")

        async with self.session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    async def create_run_state(self, run_state: RunState) -> RunState:
        """Create a new run state in the database.

        Args:
            run_state: RunState object to create

        Returns:
            Created RunState with database-generated timestamps

        Raises:
            Exception: If database operation fails
        """
        try:
            async with self.get_session() as session:
                model = run_state.to_model()
                session.add(model)
                await session.flush()
                await session.refresh(model)

                created_run = RunState.from_model(model)
                logger.info(f"Created run state: {run_state.run_id}")
                return created_run

        except Exception as e:
            logger.error(f"Failed to create run state {run_state.run_id}: {e}")
            raise

    async def get_run_state(self, run_id: str) -> Optional[RunState]:
        """Get a run state by run_id.

        Args:
            run_id: Run identifier

        Returns:
            RunState if found, None otherwise
        """
        try:
            async with self.get_session() as session:
                result = await session.execute(
                    select(RunStateModel).where(RunStateModel.run_id == run_id)
                )
                model = result.scalar_one_or_none()

                if model:
                    return RunState.from_model(model)
                return None

        except Exception as e:
            logger.error(f"Failed to get run state {run_id}: {e}")
            raise

    async def update_run_state(
        self,
        run_id: str,
        status: Optional[RunStatus] = None,
        state_data: Optional[dict] = None,
        error_message: Optional[str] = None,
        error_details: Optional[dict] = None,
        checkpoint_id: Optional[str] = None,
        total_tokens_used: Optional[int] = None,
        total_llm_calls: Optional[int] = None,
        nodes_executed: Optional[int] = None,
    ) -> Optional[RunState]:
        """Update a run state.

        Args:
            run_id: Run identifier
            status: New status (optional)
            state_data: New state data (optional)
            error_message: Error message (optional)
            error_details: Structured error details (optional)
            checkpoint_id: Checkpoint reference (optional)
            total_tokens_used: Token count (optional)
            total_llm_calls: LLM call count (optional)
            nodes_executed: Node execution count (optional)

        Returns:
            Updated RunState if found, None otherwise
        """
        try:
            async with self.get_session() as session:
                # Build update values dict
                update_values = {"updated_at": datetime.utcnow()}

                if status is not None:
                    update_values["status"] = status.value
                    # Update timestamps based on status
                    if status == RunStatus.RUNNING and not update_values.get("started_at"):
                        update_values["started_at"] = datetime.utcnow()
                    elif status in [RunStatus.COMPLETED, RunStatus.FAILED, RunStatus.CANCELLED]:
                        update_values["completed_at"] = datetime.utcnow()

                if state_data is not None:
                    update_values["state_data"] = state_data

                if error_message is not None:
                    update_values["error_message"] = error_message

                if error_details is not None:
                    update_values["error_details"] = error_details

                if checkpoint_id is not None:
                    update_values["checkpoint_id"] = checkpoint_id

                if total_tokens_used is not None:
                    update_values["total_tokens_used"] = total_tokens_used

                if total_llm_calls is not None:
                    update_values["total_llm_calls"] = total_llm_calls

                if nodes_executed is not None:
                    update_values["nodes_executed"] = nodes_executed

                # Execute update
                result = await session.execute(
                    update(RunStateModel)
                    .where(RunStateModel.run_id == run_id)
                    .values(**update_values)
                    .returning(RunStateModel)
                )

                await session.flush()
                model = result.scalar_one_or_none()

                if model:
                    await session.refresh(model)
                    logger.debug(f"Updated run state: {run_id}")
                    return RunState.from_model(model)
                return None

        except Exception as e:
            logger.error(f"Failed to update run state {run_id}: {e}")
            raise

    async def list_run_states(
        self,
        user_id: Optional[str] = None,
        status: Optional[RunStatus] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[RunState]:
        """List run states with optional filters.

        Args:
            user_id: Filter by user ID (optional)
            status: Filter by status (optional)
            limit: Maximum number of results
            offset: Offset for pagination

        Returns:
            List of RunState objects
        """
        try:
            async with self.get_session() as session:
                query = select(RunStateModel)

                if user_id:
                    query = query.where(RunStateModel.user_id == user_id)

                if status:
                    query = query.where(RunStateModel.status == status.value)

                query = query.order_by(desc(RunStateModel.created_at))
                query = query.limit(limit).offset(offset)

                result = await session.execute(query)
                models = result.scalars().all()

                return [RunState.from_model(model) for model in models]

        except Exception as e:
            logger.error(f"Failed to list run states: {e}")
            raise

    async def delete_run_state(self, run_id: str) -> bool:
        """Delete a run state.

        Args:
            run_id: Run identifier

        Returns:
            True if deleted, False if not found
        """
        try:
            async with self.get_session() as session:
                from sqlalchemy import delete

                result = await session.execute(
                    delete(RunStateModel).where(RunStateModel.run_id == run_id)
                )

                if result.rowcount > 0:
                    logger.info(f"Deleted run state: {run_id}")
                    return True
                return False

        except Exception as e:
            logger.error(f"Failed to delete run state {run_id}: {e}")
            raise

    async def get_active_runs(self, user_id: Optional[str] = None) -> List[RunState]:
        """Get all currently running runs.

        Args:
            user_id: Filter by user ID (optional)

        Returns:
            List of running RunState objects
        """
        return await self.list_run_states(
            user_id=user_id, status=RunStatus.RUNNING, limit=1000
        )

    async def cleanup_old_runs(self, days: int = 30) -> int:
        """Delete completed runs older than specified days.

        Args:
            days: Number of days to keep runs

        Returns:
            Number of runs deleted
        """
        try:
            from sqlalchemy import delete
            from datetime import timedelta

            cutoff_date = datetime.utcnow() - timedelta(days=days)

            async with self.get_session() as session:
                result = await session.execute(
                    delete(RunStateModel).where(
                        RunStateModel.completed_at < cutoff_date,
                        RunStateModel.status.in_([
                            RunStatus.COMPLETED.value,
                            RunStatus.FAILED.value,
                            RunStatus.CANCELLED.value,
                        ])
                    )
                )

                deleted_count = result.rowcount
                logger.info(f"Cleaned up {deleted_count} old runs")
                return deleted_count

        except Exception as e:
            logger.error(f"Failed to cleanup old runs: {e}")
            raise


# Singleton instance for application use
_global_db_manager: Optional[DatabaseManager] = None


async def get_database_manager() -> DatabaseManager:
    """Get or create the global database manager instance.

    Returns:
        DatabaseManager instance

    Raises:
        RuntimeError: If DATABASE_URL is not set
    """
    global _global_db_manager

    if _global_db_manager is None:
        _global_db_manager = DatabaseManager()
        await _global_db_manager.initialize()

    return _global_db_manager


async def close_database_manager():
    """Close the global database manager.

    This should be called on application shutdown.
    """
    global _global_db_manager

    if _global_db_manager:
        await _global_db_manager.close()
        _global_db_manager = None
