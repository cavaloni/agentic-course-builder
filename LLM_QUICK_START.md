# LLM Tool Quick Start Guide

## Environment Setup

### Option 1: Use OpenAI
```bash
# In your .env file
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-your-openai-api-key-here
OPENAI_MODEL=gpt-4o  # or gpt-4o-mini, gpt-4-turbo, gpt-3.5-turbo
```

### Option 2: Use Anthropic
```bash
# In your .env file
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-your-anthropic-api-key-here
ANTHROPIC_MODEL=claude-3-5-sonnet-20241022  # or claude-3-5-haiku-20241022
```

### Option 3: Use Mock (Free, No API)
```bash
# In your .env file
LLM_PROVIDER=mock
```

## Install Dependencies

```bash
pip install -e .
```

This will install:
- `openai>=1.0` - OpenAI API client
- `anthropic>=0.18` - Anthropic API client
- `tenacity>=8.2` - Retry logic

## Usage Example

```python
from src.tools.mocks import get_llm_tool
from src.tools.interfaces import LLMRequest

# Get LLM tool (respects LLM_PROVIDER env var)
llm = get_llm_tool()

# Create request
request = LLMRequest(
    system_prompt="You are a helpful assistant.",
    user_prompt="Explain quantum computing in simple terms.",
    temperature=0.7,
    max_tokens=500,
)

# Get completion
response = await llm.complete(request)

print(response.content)          # Generated text
print(response.input_tokens)     # Input tokens used
print(response.output_tokens)    # Output tokens used
print(response.model)            # Model name
print(response.finish_reason)    # Why generation stopped
```

## Streaming Example

```python
# Stream responses
async for chunk in await llm.complete_stream(request):
    print(chunk, end="", flush=True)
```

## Token Tracking

All nodes automatically track token usage in state:

```python
# In your state
state.total_llm_tokens  # Cumulative count
```

## Retry Logic

Automatic retries for:
- Rate limits (429 errors)
- Connection errors
- Up to 5 attempts
- Exponential backoff (2-60 seconds)

## Error Handling

```python
try:
    response = await llm.complete(request)
except Exception as e:
    print(f"LLM call failed: {e}")
    # Handle error gracefully
```

## Cost Estimation

Rough costs per full course generation:
- OpenAI gpt-4o: $5-15
- OpenAI gpt-4o-mini: $0.50-2
- Anthropic claude-3-5-sonnet: $3-10

## Model Selection

### OpenAI Models
- `gpt-4o` - Best quality, higher cost
- `gpt-4o-mini` - Good quality, lower cost
- `gpt-4-turbo` - Fast, capable
- `gpt-3.5-turbo` - Fastest, lowest cost

### Anthropic Models
- `claude-3-5-sonnet-20241022` - Best quality
- `claude-3-5-haiku-20241022` - Faster, cheaper
- `claude-3-opus-20240229` - Highest quality

## Troubleshooting

### "API key not found"
Ensure your API key is set in `.env`:
```bash
echo "OPENAI_API_KEY=sk-..." >> .env
```

### "Rate limit exceeded"
The tool will automatically retry. Wait or upgrade your API tier.

### "Connection error"
Check your internet connection. The tool will retry automatically.

### "Failed to parse JSON response"
The LLM may have returned invalid JSON. Check the logs for details.

## Testing Without Costs

Use mock mode for development and testing:
```bash
LLM_PROVIDER=mock python -m src.main
```

This returns deterministic mock responses without API calls.
