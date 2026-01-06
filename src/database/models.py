"""Database models for run state tracking."""

import os
import logging
from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy import Column, DateTime, String, Text, Integer, JSON, Index
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from sqlalchemy.dialects.postgresql import UUID as PGUUID

logger = logging.getLogger(__name__)

Base = declarative_base()


class RunStatus(str, Enum):
    """Status of a course builder run."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RunStateModel(Base):
    """Database model for tracking run states.

    This table stores metadata about each course builder run,
    allowing for monitoring, debugging, and resumability.
    """

    __tablename__ = "run_states"

    # Primary key
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)

    # Run identification
    run_id = Column(String(255), unique=True, nullable=False, index=True)
    user_id = Column(String(255), nullable=True, index=True)  # Optional user identification

    # Status tracking
    status = Column(String(50), nullable=False, default=RunStatus.PENDING, index=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)

    # State data
    state_data = Column(JSON, nullable=True)  # Serialized CourseBuilderState
    error_message = Column(Text, nullable=True)
    error_details = Column(JSON, nullable=True)  # Structured error information

    # Metrics
    total_tokens_used = Column(Integer, default=0)
    total_llm_calls = Column(Integer, default=0)
    nodes_executed = Column(Integer, default=0)

    # Configuration
    course_request = Column(JSON, nullable=True)  # Original request for reference

    # Checkpoint reference
    checkpoint_id = Column(String(255), nullable=True)  # Reference to checkpointer state

    def __repr__(self):
        return (
            f"<RunStateModel(run_id={self.run_id}, status={self.status}, "
            f"user_id={self.user_id}, created_at={self.created_at})>"
        )


# Indexes for efficient querying
Index("ix_run_states_status_created", RunStateModel.status, RunStateModel.created_at)
Index("ix_run_states_user_created", RunStateModel.user_id, RunStateModel.created_at)


class RunState:
    """ORM wrapper for RunStateModel.

    Provides a clean interface for working with run states
    without directly dealing with SQLAlchemy models.
    """

    def __init__(
        self,
        run_id: str,
        user_id: Optional[str] = None,
        status: RunStatus = RunStatus.PENDING,
        state_data: Optional[dict] = None,
        course_request: Optional[dict] = None,
    ):
        self.run_id = run_id
        self.user_id = user_id
        self.status = status
        self.state_data = state_data
        self.course_request = course_request
        self.error_message = None
        self.error_details = None
        self.checkpoint_id = None

        # Metrics
        self.total_tokens_used = 0
        self.total_llm_calls = 0
        self.nodes_executed = 0

        # Timestamps (set when saving to DB)
        self.created_at = None
        self.updated_at = None
        self.started_at = None
        self.completed_at = None

    @classmethod
    def from_model(cls, model: RunStateModel) -> "RunState":
        """Create a RunState from a database model."""
        run_state = cls(
            run_id=model.run_id,
            user_id=model.user_id,
            status=RunStatus(model.status),
            state_data=model.state_data,
            course_request=model.course_request,
        )
        run_state.error_message = model.error_message
        run_state.error_details = model.error_details
        run_state.checkpoint_id = model.checkpoint_id
        run_state.total_tokens_used = model.total_tokens_used or 0
        run_state.total_llm_calls = model.total_llm_calls or 0
        run_state.nodes_executed = model.nodes_executed or 0
        run_state.created_at = model.created_at
        run_state.updated_at = model.updated_at
        run_state.started_at = model.started_at
        run_state.completed_at = model.completed_at
        return run_state

    def to_model(self) -> RunStateModel:
        """Convert to a database model."""
        return RunStateModel(
            run_id=self.run_id,
            user_id=self.user_id,
            status=self.status.value,
            state_data=self.state_data,
            course_request=self.course_request,
            error_message=self.error_message,
            error_details=self.error_details,
            checkpoint_id=self.checkpoint_id,
            total_tokens_used=self.total_tokens_used,
            total_llm_calls=self.total_llm_calls,
            nodes_executed=self.nodes_executed,
        )

    def to_dict(self) -> dict:
        """Convert to dictionary for API responses."""
        return {
            "run_id": self.run_id,
            "user_id": self.user_id,
            "status": self.status.value,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "error_message": self.error_message,
            "total_tokens_used": self.total_tokens_used,
            "total_llm_calls": self.total_llm_calls,
            "nodes_executed": self.nodes_executed,
        }


def get_database_url() -> str:
    """Get database URL from environment.

    Returns:
        Database URL string

    Raises:
        ValueError: If DATABASE_URL not set
    """
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise ValueError("DATABASE_URL environment variable not set")

    # Convert sync URL to async if needed
    if database_url.startswith("postgresql://"):
        database_url = database_url.replace("postgresql://", "postgresql+asyncpg://", 1)

    return database_url
