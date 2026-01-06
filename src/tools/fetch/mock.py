from src.tools.interfaces import FetchResult, FetchTool


class MockFetchTool(FetchTool):
    """Deterministic mock fetch tool for testing."""

    async def fetch_metadata(self, url: str, timeout_seconds: int = 10) -> FetchResult:
        return FetchResult(
            url=url,
            status_code=200,
            content_type="text/html",
            title="Mock Title",
            meta_description="Mock description",
            is_accessible=True,
            error_message=None,
        )

    async def fetch_content(self, url: str, timeout_seconds: int = 30) -> tuple[FetchResult, str | None]:
        metadata = await self.fetch_metadata(url, timeout_seconds)
        return metadata, f"Mock content for {url}"
