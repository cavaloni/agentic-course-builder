# Persistence and Reliability Setup

This document describes the persistence and reliability features implemented in Phase 3.

## Overview

The course builder now includes robust persistence and reliability features:

1. **PostgreSQL Checkpointer** - Persistent state storage for graph execution
2. **Redis Checkpointer** - Alternative simpler persistence option
3. **Run State Tracking** - Database table for tracking run lifecycle
4. **Retry/Timeout Configuration** - Configurable timeouts and exponential backoff
5. **Run Manager** - Complete run lifecycle management including cancellation

## Database Setup

### Prerequisites

You need a PostgreSQL database. You can use:

- **Local PostgreSQL**: Install and run PostgreSQL locally
- **Docker**: `docker run -d -p 5432:5432 -e POSTGRES_PASSWORD=password postgres:15`
- **Cloud**: AWS RDS, Google Cloud SQL, Azure Database, etc.

### Environment Variables

Add to your `.env` file:

```bash
# PostgreSQL (recommended for production)
DATABASE_URL=postgresql://user:password@localhost:5432/coursebuilder

# OR Redis (simpler alternative)
REDIS_URL=redis://localhost:6379/0
```

### Database Migrations

#### Create Tables

```bash
python -m src.database.migrations create
```

This creates the `run_states` table with all necessary indexes.

#### Verify Database

```bash
python -m src.database.migrations verify
```

#### Drop Tables (WARNING: deletes all data)

```bash
python -m src.database.migrations drop
```

## Database Schema

### run_states Table

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| run_id | VARCHAR(255) | Unique run identifier (indexed) |
| user_id | VARCHAR(255) | Optional user ID (indexed) |
| status | VARCHAR(50) | Run status (indexed) |
| created_at | TIMESTAMP | Creation timestamp |
| updated_at | TIMESTAMP | Last update timestamp |
| started_at | TIMESTAMP | Run start timestamp |
| completed_at | TIMESTAMP | Run completion timestamp |
| state_data | JSON | Serialized course builder state |
| error_message | TEXT | Error message if failed |
| error_details | JSON | Structured error information |
| total_tokens_used | INTEGER | Total LLM tokens used |
| total_llm_calls | INTEGER | Total LLM calls made |
| nodes_executed | INTEGER | Total nodes executed |
| course_request | JSON | Original course request |
| checkpoint_id | VARCHAR(255) | Reference to checkpointer state |

### Indexes

- `ix_run_states_run_id` - For run lookups
- `ix_run_states_user_id` - For user-run lookups
- `ix_run_states_status` - For status filtering
- `ix_run_states_status_created` - For status+date queries
- `ix_run_states_user_created` - For user history queries

## Retry and Timeout Configuration

### Environment Variables

```bash
# Default settings
DEFAULT_TIMEOUT_SECONDS=300        # 5 minutes
DEFAULT_MAX_RETRIES=3              # Retry failed nodes 3 times

# Exponential backoff
BACKOFF_BASE=2.0                   # Double delay each retry
BACKOFF_MAX_SECONDS=300            # Max 5 minute delay
JITTER_ENABLED=true                # Add randomness to backoff

# Graph execution
GRAPH_TIMEOUT_SECONDS=0            # 0 = no limit

# LLM-specific
LLM_TIMEOUT_SECONDS=120            # 2 minutes
LLM_MAX_RETRIES=5                  # More retries for LLMs
LLM_BACKOFF_BASE=1.5               # Conservative backoff

# Tool-specific
TOOL_TIMEOUT_SECONDS=60            # 1 minute
TOOL_MAX_RETRIES=3

# Global limits
MAX_TOTAL_RETRIES=10               # Maximum total retries
MAX_CONSECUTIVE_FAILURES=5         # Stop after 5 consecutive failures
```

### Node-Specific Configuration

You can override settings for specific nodes:

```bash
NODE_CONFIG_syllabus_architect=600,5    # 10 min timeout, 5 retries
NODE_CONFIG_resource_finder=120,3       # 2 min timeout, 3 retries
NODE_CONFIG_lesson_writer=300,5         # 5 min timeout, 5 retries
```

## Usage

### Initialize the Run Manager

```python
from src.graph.run_manager import get_run_manager

# On application startup
run_manager = await get_run_manager()
```

### Create a Run

```python
from src.schemas.state import CourseRequest, AudienceLevel, CourseConstraints

request_data = {
    "topic": "Learn Python Programming",
    "target_audience": "beginner",
    "goals": ["Learn Python basics", "Build simple programs"],
    "constraints": {
        "total_duration_weeks": 4,
        "hours_per_week": 10,
        "format": "self_paced",
        "requires_projects": True,
        "requires_assessments": True,
        "max_modules": 12,
    }
}

run_state = await run_manager.create_run(request_data, user_id="user123")
print(f"Created run: {run_state.run_id}")
```

### Start a Run

```python
async def execute_graph(state):
    # Your graph execution logic here
    from src.graph.course_builder_graph import create_graph

    graph = create_graph()
    return await graph.ainvoke(state)

await run_manager.start_run(
    run_state.run_id,
    graph_executor=execute_graph,
)
```

### Monitor Run Progress

```python
run_state = await run_manager.get_run_state(run_id)
print(f"Status: {run_state.status}")
print(f"Tokens used: {run_state.total_tokens_used}")
print(f"Nodes executed: {run_state.nodes_executed}")
```

### Cancel a Run

```python
success = await run_manager.cancel_run(run_id)
if success:
    print("Run cancelled successfully")
```

### Resume a Failed Run

```python
run_state = await run_manager.resume_run(run_id)
if run_state:
    print(f"Run {run_id} is ready to resume")
    # Start the run again with previous state
```

### List Runs

```python
# Get all runs for a user
runs = await run_manager.list_runs(user_id="user123")

# Get only running runs
running_runs = await run_manager.list_runs(status=RunStatus.RUNNING)

# Get failed runs
failed_runs = await run_manager.list_runs(status=RunStatus.FAILED)
```

### Cleanup Old Runs

```python
# Delete runs older than 30 days
deleted_count = await run_manager.cleanup_old_runs(days=30)
print(f"Deleted {deleted_count} old runs")
```

## Connection Pooling

The database manager uses SQLAlchemy's connection pooling:

- **Pool size**: 10 connections (configurable)
- **Max overflow**: 20 additional connections (configurable)
- **Pool pre-ping**: Verifies connections before use
- **Automatic**: Connections are automatically managed

### Custom Pool Settings

```python
from src.database.manager import DatabaseManager

db_manager = DatabaseManager(
    database_url=DATABASE_URL,
    pool_size=20,      # Larger pool
    max_overflow=40,   # More overflow connections
)
await db_manager.initialize()
```

## Error Handling

### Database Connection Errors

All database operations handle connection errors gracefully:

```python
try:
    run_state = await run_manager.get_run_state(run_id)
except Exception as e:
    logger.error(f"Database error: {e}")
    # Handle error (retry, fallback, etc.)
```

### Checkpointer Errors

The checkpointer falls back to in-memory if database is unavailable:

```python
from src.graph.checkpointer import get_checkpointer

try:
    checkpointer = get_checkpointer()
    # Will log warning and use MemorySaver if no DATABASE_URL
except Exception as e:
    logger.error(f"Checkpointer error: {e}")
    # Use in-memory fallback
    from langgraph.checkpoint.memory import MemorySaver
    checkpointer = MemorySaver()
```

## Best Practices

1. **Always initialize on startup**: Call `await get_run_manager()` during app initialization
2. **Always close on shutdown**: Call `await close_run_manager()` during app shutdown
3. **Use connection pooling**: Don't create new database managers for each request
4. **Monitor active runs**: Use `get_active_run_count()` to track load
5. **Cleanup old runs**: Schedule periodic cleanup of old completed runs
6. **Set appropriate timeouts**: Balance between completion and resource usage
7. **Configure retries**: More retries for external services, fewer for fast operations

## Troubleshooting

### Database Connection Issues

```bash
# Check PostgreSQL is running
pg_isready -h localhost -p 5432

# Test connection
psql -h localhost -p 5432 -U user -d coursebuilder
```

### Checkpointer Not Working

```python
# Test checkpointer
from src.graph.checkpointer import get_checkpointer

checkpointer = get_checkpointer()
print(f"Checkpointer type: {type(checkpointer)}")
```

### Run States Not Updating

1. Check database logs
2. Verify DATABASE_URL is correct
3. Ensure tables were created: `python -m src.database.migrations verify`
4. Check database permissions

## Performance Considerations

### Indexes

The schema includes indexes for common queries:
- Run ID lookups (primary key)
- User run history
- Status filtering
- Date-based queries

### Connection Pooling

Adjust pool size based on load:
- Development: 5-10 connections
- Production: 20-50 connections
- High load: 50-100 connections

### Cleanup

Schedule regular cleanup of old runs:
```python
import asyncio
from src.graph.run_manager import get_run_manager

async def cleanup_task():
    run_manager = await get_run_manager()
    while True:
        await asyncio.sleep(86400)  # Daily
        await run_manager.cleanup_old_runs(days=30)
```

## Security

1. **Environment variables**: Never commit DATABASE_URL with credentials
2. **Connection strings**: Use SSL in production: `postgresql://...?sslmode=require`
3. **Access control**: Limit database user permissions to required tables only
4. **Backups**: Regular database backups for production deployments
