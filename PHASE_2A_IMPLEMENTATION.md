# Phase 2a: Real LLM Tool Implementation - Complete

## Overview

This implementation completes Phase 2a by integrating real OpenAI and Anthropic LLM APIs into the agentic course builder, replacing mock implementations with production-ready tools.

## What Was Implemented

### 1. Real OpenAI LLM Tool (`/var/home/cavaloni/work/agentic-course-builder/src/tools/llm/openai.py`)

**Features:**
- Full OpenAI API integration using async client
- Token usage tracking (input_tokens, output_tokens)
- Streaming support via `complete_stream()` method
- Comprehensive retry logic with exponential backoff
- Rate limit handling with automatic retries
- JSON mode support for structured outputs
- Configurable model selection via environment variables
- Proper error handling for API failures

**Key Implementation Details:**
- Uses `tenacity` library for retry logic
- Retries up to 5 times for rate limits and connection errors
- Exponential backoff from 2-60 seconds
- Supports `response_format` for JSON mode
- Environment variables: `OPENAI_API_KEY`, `OPENAI_MODEL`

### 2. Real Anthropic LLM Tool (`/var/home/cavaloni/work/agentic-course-builder/src/tools/llm/anthropic.py`)

**Features:**
- Full Anthropic API integration using async client
- Token usage tracking (input_tokens, output_tokens)
- Streaming support via `complete_stream()` method
- Comprehensive retry logic with exponential backoff
- Rate limit handling with automatic retries
- JSON mode via prompt instruction (Anthropic doesn't have native JSON mode)
- Configurable model selection via environment variables
- Proper error handling for API failures

**Key Implementation Details:**
- Uses `tenacity` library for retry logic
- Retries up to 5 times for rate limits and connection errors
- Exponential backoff from 2-60 seconds
- Adds JSON instructions to system prompt when JSON mode requested
- Environment variables: `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`

### 3. Updated Nodes to Use Real LLM Calls

#### Pedagogy Router (`/var/home/cavaloni/work/agentic-course-builder/src/nodes/pedagogy_router.py`)
- Now uses LLM to intelligently select pedagogical archetype
- Analyzes course specification, domain type, audience, and goals
- Returns detailed pedagogical configuration with rubric scores
- Tracks token usage in state
- Temperature: 0.3 for consistent decisions
- Max tokens: 2048

#### Syllabus Architect (`/var/home/cavaloni/work/agentic-course-builder/src/nodes/syllabus_architect.py`)
- Uses LLM to generate comprehensive course structure
- Creates modules with learning objectives and concept anchors
- Applies Bloom's Taxonomy for objectives
- Considers pedagogical approach from previous step
- Tracks token usage in state
- Temperature: 0.5 for creativity
- Max tokens: 4096

#### Lesson Writer (`/var/home/cavaloni/work/agentic-course-builder/src/nodes/lesson_writer.py`)
- Uses LLM to generate actual lesson content
- Creates lessons with multiple sections (intro, concept, example, practice, summary)
- Writes in markdown with proper formatting
- References curated resources when available
- Calculates appropriate number of lessons based on module duration
- Temperature: 0.6 for engaging content
- Max tokens: 4096

#### Exercise Designer (`/var/home/cavaloni/work/agentic-course-builder/src/nodes/exercise_designer.py`)
- Uses LLM to design practice exercises
- Creates exercises with rubrics, hints, and starter code
- Supports multiple exercise types (quiz, coding, project, reflection, discussion)
- Includes clear success criteria
- Designs progressive difficulty
- Temperature: 0.5 for creativity
- Max tokens: 3072

#### Course Editor (`/var/home/cavaloni/work/agentic-course-builder/src/nodes/course_editor.py`)
- Assembles final course from completed modules
- Optionally uses LLM to improve course based on verification feedback
- Reviews curriculum verification issues
- Suggests targeted improvements
- Temperature: 0.4 for focused improvements
- Max tokens: 1024

### 4. Configuration Updates

#### Tool Factory (`/var/home/cavaloni/work/agentic-course-builder/src/tools/mocks.py`)
- Updated `get_llm_tool()` to support OpenAI and Anthropic
- Respects `LLM_PROVIDER` environment variable
- Supports `OPENAI_MODEL` and `ANTHROPIC_MODEL` configuration
- Provides helpful error messages for missing API keys

#### Dependencies (`/var/home/cavaloni/work/agentic-course-builder/pyproject.toml`)
- Added `openai>=1.0` for OpenAI API
- Added `anthropic>=0.18` for Anthropic API
- Added `tenacity>=8.2` for retry logic

#### Environment Configuration (`/var/home/cavaloni/work/agentic-course-builder/.env.example`)
- Documented `LLM_PROVIDER` options (mock, openai, anthropic)
- Added `OPENAI_API_KEY` and `OPENAI_MODEL` settings
- Added `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL` settings
- Included documentation for model options

## Token Usage Tracking

All LLM calls now track token usage in the `CourseBuilderState`:
- `total_llm_tokens`: Cumulative token count across all LLM calls
- Updated after each LLM completion
- Includes both input and output tokens
- Can be used for cost tracking and optimization

## Error Handling

Comprehensive error handling implemented:
1. **Retry Logic**: Automatic retries for rate limits and connection errors
2. **Graceful Degradation**: Nodes return partial results on failure
3. **Error Messages**: Clear error messages for debugging
4. **Logging**: Print statements for critical errors
5. **Validation**: JSON parsing with fallback handling

## Usage Instructions

### Setup

1. Install dependencies:
```bash
pip install -e .
```

2. Configure environment variables in `.env`:

For OpenAI:
```bash
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-your-key-here
OPENAI_MODEL=gpt-4o  # Optional
```

For Anthropic:
```bash
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-your-key-here
ANTHROPIC_MODEL=claude-3-5-sonnet-20241022  # Optional
```

For testing (no API calls):
```bash
LLM_PROVIDER=mock
```

### Running the Course Builder

The graph will automatically use the configured LLM provider:

```python
from src.graph.course_builder_graph import build_course_graph

# Build and run the graph
graph = await build_course_graph()
result = await graph.ainvoke({"course_request": request})
```

## Node Signatures

All updated nodes are now async:
- `pedagogy_router_node(state: CourseBuilderState) -> dict`
- `syllabus_architect_node(state: CourseBuilderState) -> dict`
- `lesson_writer_node(state: ModuleProcessorState) -> dict`
- `exercise_designer_node(state: ModuleProcessorState) -> dict`
- `course_editor_node(state: CourseBuilderState) -> dict`

## Temperature Settings

Different nodes use different temperatures for optimal results:
- Pedagogy Router: 0.3 (consistent decisions)
- Syllabus Architect: 0.5 (balanced creativity)
- Lesson Writer: 0.6 (engaging content)
- Exercise Designer: 0.5 (balanced creativity)
- Course Editor: 0.4 (focused improvements)

## Token Limits

Each node has appropriate max_tokens settings:
- Pedagogy Router: 2048
- Syllabus Architect: 4096
- Lesson Writer: 4096
- Exercise Designer: 3072
- Course Editor: 1024

## JSON Mode

Most nodes use JSON mode for structured outputs:
- Ensures parseable responses
- Matches Pydantic model schemas
- OpenAI: Native `response_format={"type": "json_object"}`
- Anthropic: Prompt-based JSON enforcement

## Retry Configuration

Default retry settings:
- Max attempts: 5
- Backoff multiplier: 1.0
- Min wait: 2 seconds
- Max wait: 60 seconds
- Retriable errors: RateLimitError, APIConnectionError

## Testing

To test with mock LLM (no API calls):
```bash
LLM_PROVIDER=mock python -m src.main
```

To test with real API:
```bash
LLM_PROVIDER=openai OPENAI_API_KEY=sk-... python -m src.main
```

## Cost Considerations

Real LLM usage will incur API costs:
- OpenAI gpt-4o: ~$5-15 per full course
- OpenAI gpt-4o-mini: ~$0.50-2 per full course
- Anthropic claude-3-5-sonnet: ~$3-10 per full course
- Actual costs vary by course complexity and length

## Future Enhancements

Potential improvements for future phases:
1. Streaming responses for real-time progress
2. Caching to reduce redundant API calls
3. Token budget management per node
4. Cost estimation before generation
5. Fallback to cheaper models for sub-tasks
6. Prompt optimization for lower token usage
7. Batch processing for multiple modules
8. Custom retry policies per node type

## Files Modified

### LLM Tools
- `/var/home/cavaloni/work/agentic-course-builder/src/tools/llm/openai.py` - Complete rewrite
- `/var/home/cavaloni/work/agentic-course-builder/src/tools/llm/anthropic.py` - Complete rewrite
- `/var/home/cavaloni/work/agentic-course-builder/src/tools/llm/__init__.py` - Updated exports
- `/var/home/cavaloni/work/agentic-course-builder/src/tools/llm/base.py` - Updated exports

### Nodes
- `/var/home/cavaloni/work/agentic-course-builder/src/nodes/pedagogy_router.py` - Complete rewrite
- `/var/home/cavaloni/work/agentic-course-builder/src/nodes/syllabus_architect.py` - Complete rewrite
- `/var/home/cavaloni/work/agentic-course-builder/src/nodes/lesson_writer.py` - Complete rewrite
- `/var/home/cavaloni/work/agentic-course-builder/src/nodes/exercise_designer.py` - Complete rewrite
- `/var/home/cavaloni/work/agentic-course-builder/src/nodes/course_editor.py` - Complete rewrite

### Configuration
- `/var/home/cavaloni/work/agentic-course-builder/src/tools/mocks.py` - Updated get_llm_tool()
- `/var/home/cavaloni/work/agentic-course-builder/pyproject.toml` - Added dependencies
- `/var/home/cavaloni/work/agentic-course-builder/.env.example` - Updated documentation
- `/var/home/cavaloni/work/agentic-course-builder/src/graph/course_builder_graph.py` - Made async

## Verification

All files compile without syntax errors:
```bash
python -m py_compile src/tools/llm/openai.py
python -m py_compile src/tools/llm/anthropic.py
python -m py_compile src/nodes/pedagogy_router.py
python -m py_compile src/nodes/syllabus_architect.py
python -m py_compile src/nodes/lesson_writer.py
python -m py_compile src/nodes/exercise_designer.py
python -m py_compile src/nodes/course_editor.py
```

## Summary

Phase 2a is complete. The course builder now has:
- Production-ready OpenAI integration
- Production-ready Anthropic integration
- Real LLM calls in all content generation nodes
- Token usage tracking
- Comprehensive error handling and retry logic
- Environment-based provider selection
- Mock mode for testing without API costs

The implementation is ready for Phase 2b (real search and fetch tools).
