"""Database migration utilities."""

import asyncio
import logging
import sys

from ..database.manager import DatabaseManager
from ..database.models import get_database_url

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def create_database_tables():
    """Create all database tables.

    This function should be run once to set up the database schema.
    It will create the run_states table and all necessary indexes.

    Usage:
        python -m src.database.migrations create
    """
    try:
        database_url = get_database_url()
        logger.info(f"Connecting to database: {database_url}")

        db_manager = DatabaseManager(database_url)
        await db_manager.initialize()

        logger.info("Creating database tables...")
        await db_manager.create_tables()

        logger.info("Database tables created successfully!")
        await db_manager.close()

    except Exception as e:
        logger.error(f"Failed to create database tables: {e}")
        sys.exit(1)


async def drop_database_tables():
    """Drop all database tables.

    WARNING: This will delete all data!

    Usage:
        python -m src.database.migrations drop
    """
    try:
        database_url = get_database_url()
        logger.info(f"Connecting to database: {database_url}")

        from sqlalchemy.ext.asyncio import create_async_engine
        from ..database.models import Base

        engine = create_async_engine(database_url)

        async with engine.begin() as conn:
            logger.warning("Dropping all database tables...")
            await conn.run_sync(Base.metadata.drop_all)

        await engine.dispose()

        logger.info("Database tables dropped successfully!")

    except Exception as e:
        logger.error(f"Failed to drop database tables: {e}")
        sys.exit(1)


async def verify_database():
    """Verify database connection and table existence.

    Usage:
        python -m src.database.migrations verify
    """
    try:
        database_url = get_database_url()
        logger.info(f"Connecting to database: {database_url}")

        db_manager = DatabaseManager(database_url)
        await db_manager.initialize()

        # Try to query the run_states table
        from ..database.manager import DatabaseManager
        from sqlalchemy import text

        async with db_manager.get_session() as session:
            result = await session.execute(
                text("SELECT COUNT(*) FROM run_states")
            )
            count = result.scalar()
            logger.info(f"Database connection successful. Run states count: {count}")

        await db_manager.close()

    except Exception as e:
        logger.error(f"Database verification failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Database migration utilities")
    parser.add_argument(
        "command",
        choices=["create", "drop", "verify"],
        help="Command to execute"
    )

    args = parser.parse_args()

    if args.command == "create":
        asyncio.run(create_database_tables())
    elif args.command == "drop":
        asyncio.run(drop_database_tables())
    elif args.command == "verify":
        asyncio.run(verify_database())
