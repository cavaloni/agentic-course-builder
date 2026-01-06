from src.tools.interfaces import SearchResult, SearchTool


class MockSearchTool(SearchTool):
    """Deterministic mock search tool for testing."""

    async def search(
        self,
        query: str,
        num_results: int = 10,
        site_filter: str | None = None,
        recency_days: int | None = None,
    ) -> list[SearchResult]:
        results = []
        for i in range(num_results):
            results.append(
                SearchResult(
                    url=f"https://example.com/{query.replace(' ', '-')}/{i}",
                    title=f"{query.title()} Resource {i + 1}",
                    snippet=f"Mock result for {query}",
                    source_domain="example.com",
                )
            )
        return results
