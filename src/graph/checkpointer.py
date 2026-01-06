"""Checkpointer implementation with PostgreSQL and Redis support."""

import os
import logging
from typing import Optional

from langgraph.checkpoint.memory import MemorySaver

logger = logging.getLogger(__name__)


def get_checkpointer():
    """Return a checkpointer based on environment configuration.

    Priority:
    1. PostgreSQL (if DATABASE_URL is set)
    2. Redis (if REDIS_URL is set)
    3. In-memory (fallback for development)

    Environment Variables:
        DATABASE_URL: PostgreSQL connection string
            Example: postgresql://user:password@localhost:5432/dbname
        REDIS_URL: Redis connection string
            Example: redis://localhost:6379/0
    """
    database_url = os.getenv("DATABASE_URL")
    redis_url = os.getenv("REDIS_URL")

    if database_url:
        return _get_postgres_checkpointer(database_url)
    elif redis_url:
        return _get_redis_checkpointer(redis_url)
    else:
        logger.warning(
            "No DATABASE_URL or REDIS_URL found. "
            "Using in-memory checkpointer (not suitable for production)."
        )
        return MemorySaver()


def _get_postgres_checkpointer(database_url: str):
    """Create a PostgreSQL checkpointer.

    Args:
        database_url: PostgreSQL connection string

    Returns:
        PostgresSaver instance

    Raises:
        ImportError: If psycopg is not installed
        Exception: If connection fails
    """
    try:
        from langgraph.checkpoint.postgres import PostgresSaver

        logger.info(f"Initializing PostgreSQL checkpointer")
        checkpointer = PostgresSaver.from_conn_string(database_url)

        # Setup the database schema if needed
        try:
            checkpointer.setup()
            logger.info("PostgreSQL checkpointer schema initialized")
        except Exception as e:
            logger.debug(f"Schema setup may have already been done: {e}")

        return checkpointer

    except ImportError as e:
        logger.error(
            "PostgreSQL checkpointer requested but dependencies not installed. "
            "Install with: pip install psycopg[binary]"
        )
        raise ImportError(
            "PostgreSQL dependencies not found. "
            "Install with: pip install 'psycopg[binary]'"
        ) from e
    except Exception as e:
        logger.error(f"Failed to initialize PostgreSQL checkpointer: {e}")
        raise


def _get_redis_checkpointer(redis_url: str):
    """Create a Redis checkpointer.

    Args:
        redis_url: Redis connection string

    Returns:
        RedisSaver instance

    Raises:
        ImportError: If redis is not installed
        Exception: If connection fails
    """
    try:
        from langgraph.checkpoint.redis import RedisSaver

        logger.info(f"Initializing Redis checkpointer")
        checkpointer = RedisSaver.from_conn_string(redis_url)

        # Test the connection
        try:
            import redis
            redis_client = redis.from_url(redis_url)
            redis_client.ping()
            logger.info("Redis connection successful")
        except Exception as e:
            logger.warning(f"Redis connection test failed: {e}")

        return checkpointer

    except ImportError as e:
        logger.error(
            "Redis checkpointer requested but dependencies not installed. "
            "Install with: pip install redis"
        )
        raise ImportError(
            "Redis dependencies not found. "
            "Install with: pip install redis"
        ) from e
    except Exception as e:
        logger.error(f"Failed to initialize Redis checkpointer: {e}")
        raise


def create_checkpointer_tables(database_url: str):
    """Create database tables for checkpointer.

    This is a convenience function for manual setup.

    Args:
        database_url: PostgreSQL connection string

    Raises:
        ImportError: If psycopg is not installed
    """
    try:
        from langgraph.checkpoint.postgres import PostgresSaver

        logger.info(f"Creating PostgreSQL checkpointer tables")
        checkpointer = PostgresSaver.from_conn_string(database_url)
        checkpointer.setup()
        logger.info("PostgreSQL tables created successfully")

    except ImportError as e:
        logger.error("PostgreSQL dependencies not found")
        raise ImportError(
            "PostgreSQL dependencies not found. "
            "Install with: pip install 'psycopg[binary]'"
        ) from e
