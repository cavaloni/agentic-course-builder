# API Reference

This document provides a complete reference for the Agentic Course Builder API endpoints.

## Base URL

- **Local**: `http://localhost:8000`
- **Production**: `https://your-app.fly.dev`

## Authentication

Currently, the API does not require authentication. This may change in future versions.

## API Endpoints

### Health Check

Check if the service is running.

```http
GET /health
```

**Response**:
```json
{
  "status": "healthy"
}
```

---

### Build Course (Synchronous)

Build a course and wait for completion. Suitable for testing and small courses.

```http
POST /api/v1/build
Content-Type: application/json
```

**Request Body**:
```json
{
  "course_request": {
    "topic": "Python programming for beginners",
    "target_audience": "beginner",
    "goals": ["Write Python scripts", "Use basic data structures"],
    "constraints": {
      "total_duration_weeks": 8,
      "hours_per_week": 5,
      "format": "self_paced",
      "requires_projects": true,
      "requires_assessments": true,
      "max_modules": 12
    },
    "tone_preference": "friendly and practical",
    "pedagogy_preference": null,
    "additional_context": "Focus on practical examples"
  }
}
```

**Response**:
```json
{
  "course_spec": {
    "id": "uuid",
    "topic": "...",
    "target_audience": "beginner",
    "goals": [...],
    "constraints": {...},
    "domain_type": "skill",
    "prerequisite_depth": "light",
    "estimated_complexity": 0.4
  },
  "pedagogy_plan": {
    "id": "uuid",
    "primary_archetype": "toolchain_first",
    "selection_rationale": "...",
    "theory_practice_ratio": 0.4
  },
  "syllabus_plan": {
    "id": "uuid",
    "title": "...",
    "modules": [...],
    "total_hours": 40,
    "total_weeks": 8
  },
  "link_verification_report": {
    "id": "uuid",
    "total_links": 25,
    "valid_links": 25,
    "dead_link_count": 0
  },
  "final_course": {
    "manifest": {...},
    "rendered_outputs": [...]
  }
}
```

---

### Build Course (Streaming)

Build a course with real-time progress updates via Server-Sent Events (SSE).

```http
POST /api/v1/build/stream
Content-Type: application/json
```

**Request Body**: Same as synchronous endpoint

**Response**: Server-Sent Events stream

**Event Types**:

1. **progress** - Node execution progress
```json
event: progress
data: {
  "node": "pedagogy_router",
  "status": "completed",
  "message": "Completed pedagogy_router",
  "timestamp": "2024-01-01T12:00:00.000Z",
  "metadata": {
    "course_spec_created": true
  }
}
```

2. **error** - Error during execution
```json
event: error
data: {
  "error": "Failed to generate syllabus",
  "node": "syllabus_architect",
  "timestamp": "2024-01-01T12:00:00.000Z"
}
```

3. **completion** - Final result
```json
event: completion
data: {
  "status": "completed",
  "timestamp": "2024-01-01T12:00:00.000Z",
  "result": {
    "course_spec": {...},
    "pedagogy_plan": {...},
    "syllabus_plan": {...},
    "final_course": {...}
  }
}
```

4. **heartbeat** - Keep-alive events
```json
event: heartbeat
data: {
  "timestamp": "2024-01-01T12:00:00.000Z"
}
```

---

### Run Management (Background Processing)

For long-running courses, use the run management endpoints to process in the background.

#### Create Run

Start a new build process in the background.

```http
POST /api/v1/runs
Content-Type: application/json
```

**Request Body**: Same as build endpoints

**Response**:
```json
{
  "run_id": "uuid",
  "status": "pending",
  "created_at": "2024-01-01T12:00:00.000Z"
}
```

#### Get Run Status

Check the status of a running or completed build.

```http
GET /api/v1/runs/{run_id}
```

**Response**:
```json
{
  "run_id": "uuid",
  "status": "completed",
  "created_at": "2024-01-01T12:00:00.000Z",
  "updated_at": "2024-01-01T12:05:00.000Z",
  "completed_at": "2024-01-01T12:05:00.000Z",
  "error": null,
  "result": {
    "course_spec": {...},
    "pedagogy_plan": {...},
    "syllabus_plan": {...},
    "final_course": {...}
  }
}
```

**Status Values**:
- `pending` - Waiting to start
- `running` - Currently processing
- `completed` - Finished successfully
- `failed` - Error occurred
- `cancelled` - Was cancelled

#### Stream Run Events

Stream events for a specific run using SSE.

```http
GET /api/v1/runs/{run_id}/stream
```

**Response**: Server-Sent Events (same format as `/build/stream`)

#### Cancel Run

Cancel a running or pending build.

```http
DELETE /api/v1/runs/{run_id}
```

**Response**:
```json
{
  "run_id": "uuid",
  "status": "cancelled"
}
```

---

## Data Models

### CourseRequest

```json
{
  "topic": "string (3-500 chars)",
  "target_audience": "beginner|intermediate|advanced",
  "goals": ["string (1-10 items)"],
  "constraints": {
    "total_duration_weeks": "integer (1-52)",
    "hours_per_week": "float (1-40)",
    "format": "self_paced|cohort|hybrid",
    "requires_projects": "boolean",
    "requires_assessments": "boolean",
    "max_modules": "integer (1-50)"
  },
  "tone_preference": "string (optional)",
  "pedagogy_preference": "psych_first|concept_first|project_first|toolchain_first|exam_first|case_study_first (optional)",
  "additional_context": "string (optional)"
}
```

### PedagogyArchetype

- `psych_first` - Motivation/mental models before tactics
- `concept_first` - Theory → principles → application
- `project_first` - Build early, backfill concepts
- `toolchain_first` - Practical wins → deeper theory
- `exam_first` - Constraint-driven for credentials
- `case_study_first` - Real failures → principles → practice

### RenderOutput

```json
{
  "suggested_path": "string (e.g., 'lessons/python-basics.mdx')",
  "content": "string (MDX/HTML content)",
  "format": "string (mdx|html|json)"
}
```

---

## Error Handling

All endpoints return appropriate HTTP status codes:

- `200` - Success
- `400` - Bad request (invalid input)
- `404` - Not found (invalid run_id)
- `500` - Internal server error

**Error Response Format**:
```json
{
  "detail": "Error description"
}
```

---

## Rate Limiting

Rate limiting may be enabled via the `RATE_LIMIT_PER_MINUTE` environment variable.

---

## CORS

CORS is configurable via the `CORS_ORIGINS` environment variable (comma-separated list).

---

## Interactive Documentation

When running locally, visit:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

These provide interactive API documentation with request/response examples.
