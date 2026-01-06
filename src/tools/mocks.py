import os

from src.tools.fetch.httpx_fetcher import HttpxFetchTool
from src.tools.fetch.mock import MockFetchTool
from src.tools.llm.anthropic import AnthropicLLMTool
from src.tools.llm.mock import MockLLMTool
from src.tools.llm.openai import OpenAILLMTool
from src.tools.render.mdx_renderer import MdxRenderer
from src.tools.search.brave import BraveSearchTool
from src.tools.search.mock import MockSearchTool
from src.tools.search.serper import SerperSearchTool


def get_search_tool():
    """Get search tool instance based on environment configuration.

    Supports:
    - mock: Mock search for testing (default)
    - serper: Real Serper.dev API (requires SERPER_API_KEY)
    - brave: Real Brave Search API (requires BRAVE_API_KEY)

    Returns:
        Search tool instance

    Raises:
        ValueError: If provider is unsupported or API key is missing
    """
    provider = os.getenv("SEARCH_PROVIDER", "mock").lower()

    if provider == "mock":
        return MockSearchTool()

    if provider == "serper":
        return SerperSearchTool()

    if provider == "brave":
        return BraveSearchTool()

    raise ValueError(
        f"Unsupported search provider: {provider}. "
        "Supported providers: mock, serper, brave"
    )


def get_fetch_tool():
    """Get fetch tool instance based on environment configuration.

    Supports:
    - mock: Mock fetch for testing (default)
    - httpx: Real HTTP fetch using httpx

    Returns:
        Fetch tool instance

    Raises:
        ValueError: If provider is unsupported
    """
    provider = os.getenv("FETCH_PROVIDER", "mock").lower()

    if provider == "mock":
        return MockFetchTool()

    if provider == "httpx":
        return HttpxFetchTool()

    raise ValueError(
        f"Unsupported fetch provider: {provider}. "
        "Supported providers: mock, httpx"
    )


def get_llm_tool():
    """Get LLM tool instance based on environment configuration.

    Supports:
    - mock: Mock LLM for testing
    - openai: Real OpenAI API (requires OPENAI_API_KEY)
    - anthropic: Real Anthropic API (requires ANTHROPIC_API_KEY)

    Returns:
        LLM tool instance

    Raises:
        ValueError: If provider is unsupported or API key is missing
    """
    provider = os.getenv("LLM_PROVIDER", "mock")

    if provider == "mock":
        return MockLLMTool()

    if provider == "openai":
        model = os.getenv("OPENAI_MODEL", "gpt-4o")
        return OpenAILLMTool(model=model)

    if provider == "anthropic":
        model = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022")
        return AnthropicLLMTool(model=model)

    raise ValueError(
        f"Unsupported LLM provider: {provider}. "
        "Supported providers: mock, openai, anthropic"
    )


def get_renderer():
    """Get the MDX renderer."""
    return MdxRenderer()
