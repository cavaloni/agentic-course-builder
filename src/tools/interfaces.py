from abc import ABC, abstractmethod
from typing import Optional

from pydantic import BaseModel


class SearchResult(BaseModel):
    """Result from a search tool."""

    url: str
    title: str
    snippet: str
    source_domain: str


class SearchTool(ABC):
    """Interface for web search functionality."""

    @abstractmethod
    async def search(
        self,
        query: str,
        num_results: int = 10,
        site_filter: Optional[str] = None,
        recency_days: Optional[int] = None,
    ) -> list[SearchResult]:
        """Execute a web search and return results."""
        raise NotImplementedError


class FetchResult(BaseModel):
    """Result from fetching a URL."""

    url: str
    status_code: int
    content_type: Optional[str]
    title: Optional[str]
    meta_description: Optional[str]
    is_accessible: bool
    error_message: Optional[str]


class FetchTool(ABC):
    """Interface for HTTP fetching and validation."""

    @abstractmethod
    async def fetch_metadata(self, url: str, timeout_seconds: int = 10) -> FetchResult:
        """Fetch URL metadata without full content."""
        raise NotImplementedError

    @abstractmethod
    async def fetch_content(
        self, url: str, timeout_seconds: int = 30
    ) -> tuple[FetchResult, Optional[str]]:
        """Fetch full content from URL."""
        raise NotImplementedError


class LLMRequest(BaseModel):
    """Request to an LLM."""

    system_prompt: str
    user_prompt: str
    temperature: float = 0.7
    max_tokens: int = 4096
    response_format: Optional[dict] = None


class LLMResponse(BaseModel):
    """Response from an LLM."""

    content: str
    input_tokens: int
    output_tokens: int
    model: str
    finish_reason: str


class LLMTool(ABC):
    """Interface for LLM interactions."""

    @abstractmethod
    async def complete(self, request: LLMRequest) -> LLMResponse:
        """Generate a completion."""
        raise NotImplementedError


class RenderOutput(BaseModel):
    """Output from rendering."""

    suggested_path: str  # Suggested path/slug for the content, not an actual file write
    content: str
    format: str


class Renderer(ABC):
    """Interface for content rendering."""

    @abstractmethod
    def render_lesson(self, lesson, template: str) -> RenderOutput:
        """Render a lesson to MDX/HTML."""
        raise NotImplementedError

    @abstractmethod
    def render_course_manifest(self, course: dict) -> RenderOutput:
        """Render course navigation/manifest."""
        raise NotImplementedError

    @abstractmethod
    def render_site(self, course: dict, output_dir: str) -> list[RenderOutput]:
        """Render complete course site."""
        raise NotImplementedError
