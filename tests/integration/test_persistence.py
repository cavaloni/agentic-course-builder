"""Integration tests for persistence and reliability features."""

import pytest
import os
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from src.database.models import RunState, RunStatus
from src.database.manager import DatabaseManager
from src.config.retry import RetryConfig, NodeTimeoutConfig, get_retry_config, reset_retry_config
from src.graph.checkpointer import get_checkpointer
from src.graph.run_manager import RunManager


@pytest.fixture
def mock_database_url():
    """Provide a mock database URL for testing."""
    return "postgresql+asyncpg://test:test@localhost/test_db"


@pytest.fixture
def retry_config():
    """Provide a retry config for testing."""
    reset_retry_config()  # Reset to ensure clean state
    config = RetryConfig(
        default_timeout_seconds=60,
        default_max_retries=2,
        backoff_base=2.0,
        backoff_max_seconds=100,
    )
    return config


class TestRetryConfig:
    """Test retry configuration."""

    def test_default_config(self):
        """Test default retry configuration."""
        reset_retry_config()
        config = get_retry_config()

        assert config.default_timeout_seconds == 300
        assert config.default_max_retries == 3
        assert config.backoff_base == 2.0
        assert config.backoff_max_seconds == 300

    def test_get_node_config_default(self, retry_config):
        """Test getting default node configuration."""
        config = retry_config.get_node_config("test_node")

        assert isinstance(config, NodeTimeoutConfig)
        assert config.node_name == "test_node"
        assert config.timeout_seconds == 60
        assert config.max_retries == 2

    def test_get_node_config_llm(self, retry_config):
        """Test LLM node gets appropriate configuration."""
        config = retry_config.get_node_config("syllabus_architect")

        assert config.timeout_seconds == retry_config.llm_timeout_seconds
        assert config.max_retries == retry_config.llm_max_retries

    def test_get_node_config_tool(self, retry_config):
        """Test tool node gets appropriate configuration."""
        config = retry_config.get_node_config("fetch_resource")

        assert config.timeout_seconds == retry_config.tool_timeout_seconds
        assert config.max_retries == retry_config.tool_max_retries

    def test_add_node_config(self, retry_config):
        """Test adding custom node configuration."""
        retry_config.add_node_config(
            "custom_node",
            timeout_seconds=120,
            max_retries=5,
        )

        config = retry_config.get_node_config("custom_node")
        assert config.timeout_seconds == 120
        assert config.max_retries == 5

    def test_retry_delay_calculation(self, retry_config):
        """Test exponential backoff delay calculation."""
        config = retry_config.get_node_config("test_node")

        # Test exponential backoff
        delay_0 = config.get_retry_delay(0)
        delay_1 = config.get_retry_delay(1)
        delay_2 = config.get_retry_delay(2)

        # With jitter, exact values will vary, but should increase
        assert 0 <= delay_0 < 5  # First retry should be quick
        assert delay_1 > delay_0  # Second retry should be longer
        assert delay_2 > delay_1  # Third retry should be longer still

    def test_to_dict(self, retry_config):
        """Test converting configuration to dictionary."""
        config_dict = retry_config.to_dict()

        assert config_dict["default_timeout_seconds"] == 60
        assert config_dict["default_max_retries"] == 2
        assert "node_configs" in config_dict


class TestRunState:
    """Test RunState model."""

    def test_create_run_state(self):
        """Test creating a RunState."""
        run_state = RunState(
            run_id="test-run-1",
            user_id="user-123",
            status=RunStatus.PENDING,
            state_data={"test": "data"},
        )

        assert run_state.run_id == "test-run-1"
        assert run_state.user_id == "user-123"
        assert run_state.status == RunStatus.PENDING
        assert run_state.state_data == {"test": "data"}

    def test_to_dict(self):
        """Test converting RunState to dictionary."""
        run_state = RunState(
            run_id="test-run-1",
            user_id="user-123",
            status=RunStatus.PENDING,
        )

        # Mock timestamps
        run_state.created_at = datetime(2024, 1, 1, 12, 0, 0)
        run_state.updated_at = datetime(2024, 1, 1, 12, 0, 0)

        result = run_state.to_dict()

        assert result["run_id"] == "test-run-1"
        assert result["status"] == "pending"
        assert result["created_at"] == "2024-01-01T12:00:00"


class TestDatabaseManager:
    """Test database manager."""

    @pytest.fixture
    def db_manager(self, mock_database_url):
        """Create a database manager for testing."""
        return DatabaseManager(mock_database_url)

    def test_initialization(self, db_manager):
        """Test database manager initialization."""
        assert db_manager.database_url == mock_database_url
        assert db_manager.pool_size == 10
        assert db_manager.max_overflow == 20
        assert db_manager.engine is None

    @pytest.mark.asyncio
    async def test_initialize_engine(self, db_manager):
        """Test engine initialization (mocked)."""
        with patch("src.database.manager.create_async_engine") as mock_engine:
            mock_engine.return_value = MagicMock()

            await db_manager.initialize()

            assert db_manager.engine is not None
            mock_engine.assert_called_once()


class TestRunManager:
    """Test run manager."""

    @pytest.fixture
    def run_manager(self):
        """Create a run manager for testing."""
        return RunManager()

    @pytest.fixture
    def mock_db_manager(self):
        """Create a mock database manager."""
        manager = MagicMock(spec=DatabaseManager)
        manager.engine = MagicMock()

        # Mock async methods
        manager.create_run_state = AsyncMock()
        manager.get_run_state = AsyncMock()
        manager.update_run_state = AsyncMock()
        manager.list_run_states = AsyncMock(return_value=[])
        manager.close = AsyncMock()

        return manager

    def test_initialization(self, run_manager):
        """Test run manager initialization."""
        assert run_manager.db_manager is None
        assert run_manager.retry_config is not None
        assert run_manager._active_runs == {}

    @pytest.mark.asyncio
    async def test_initialize(self, run_manager, mock_db_manager):
        """Test run manager initialization."""
        run_manager.db_manager = mock_db_manager

        await run_manager.initialize()

        assert run_manager.db_manager is not None

    @pytest.mark.asyncio
    async def test_create_run(self, run_manager, mock_db_manager):
        """Test creating a run."""
        run_manager.db_manager = mock_db_manager

        # Mock the created run state
        mock_run_state = RunState(
            run_id="test-run-1",
            user_id="user-123",
            status=RunStatus.PENDING,
        )
        mock_run_state.created_at = datetime.utcnow()
        mock_run_state.updated_at = datetime.utcnow()

        mock_db_manager.create_run_state.return_value = mock_run_state

        course_request = {"topic": "Test Course"}

        result = await run_manager.create_run(course_request, "user-123")

        assert result.run_id == "test-run-1"
        assert result.status == RunStatus.PENDING
        mock_db_manager.create_run_state.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_run_state(self, run_manager, mock_db_manager):
        """Test getting a run state."""
        run_manager.db_manager = mock_db_manager

        mock_run_state = RunState(
            run_id="test-run-1",
            status=RunStatus.RUNNING,
        )
        mock_db_manager.get_run_state.return_value = mock_run_state

        result = await run_manager.get_run_state("test-run-1")

        assert result.run_id == "test-run-1"
        assert result.status == RunStatus.RUNNING
        mock_db_manager.get_run_state.assert_called_once_with("test-run-1")

    @pytest.mark.asyncio
    async def test_cancel_run(self, run_manager, mock_db_manager):
        """Test cancelling a run."""
        run_manager.db_manager = mock_db_manager

        # Mock existing run
        mock_run_state = RunState(
            run_id="test-run-1",
            status=RunStatus.RUNNING,
        )
        mock_db_manager.get_run_state.return_value = mock_run_state
        mock_db_manager.update_run_state.return_value = mock_run_state

        result = await run_manager.cancel_run("test-run-1")

        assert result is True
        mock_db_manager.update_run_state.assert_called_once()

    @pytest.mark.asyncio
    async def test_resume_run(self, run_manager, mock_db_manager):
        """Test resuming a run."""
        run_manager.db_manager = mock_db_manager

        # Mock failed run with state data
        mock_run_state = RunState(
            run_id="test-run-1",
            status=RunStatus.FAILED,
            state_data={"test": "data"},
        )
        mock_db_manager.get_run_state.return_value = mock_run_state
        mock_db_manager.update_run_state.return_value = mock_run_state

        result = await run_manager.resume_run("test-run-1")

        assert result is not None
        mock_db_manager.update_run_state.assert_called_once()

    def test_get_active_run_count(self, run_manager):
        """Test getting active run count."""
        import asyncio

        # Add some mock tasks
        run_manager._active_runs["run-1"] = MagicMock()
        run_manager._active_runs["run-2"] = MagicMock()

        count = run_manager.get_active_run_count()

        assert count == 2


class TestCheckpointer:
    """Test checkpointer functionality."""

    def test_get_checkpointer_memory(self):
        """Test getting in-memory checkpointer when no DB configured."""
        # Ensure no database URL is set
        if "DATABASE_URL" in os.environ:
            del os.environ["DATABASE_URL"]
        if "REDIS_URL" in os.environ:
            del os.environ["REDIS_URL"]

        checkpointer = get_checkpointer()

        # Should fallback to MemorySaver
        assert checkpointer is not None
        assert type(checkpointer).__name__ == "MemorySaver"

    @patch("src.graph.checkpointer._get_postgres_checkpointer")
    def test_get_checkpointer_postgres(self, mock_postgres):
        """Test getting PostgreSQL checkpointer."""
        os.environ["DATABASE_URL"] = "postgresql://test:test@localhost/test"

        mock_checkpointer = MagicMock()
        mock_postgres.return_value = mock_checkpointer

        checkpointer = get_checkpointer()

        mock_postgres.assert_called_once()

    @patch("src.graph.checkpointer._get_redis_checkpointer")
    def test_get_checkpointer_redis(self, mock_redis):
        """Test getting Redis checkpointer."""
        # Remove DATABASE_URL to test Redis fallback
        if "DATABASE_URL" in os.environ:
            del os.environ["DATABASE_URL"]

        os.environ["REDIS_URL"] = "redis://localhost:6379/0"

        mock_checkpointer = MagicMock()
        mock_redis.return_value = mock_checkpointer

        checkpointer = get_checkpointer()

        mock_redis.assert_called_once()

        # Clean up
        del os.environ["REDIS_URL"]
