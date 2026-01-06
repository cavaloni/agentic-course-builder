import os
from typing import Optional

import httpx

from src.tools.interfaces import SearchResult, SearchTool


class SerperSearchTool(SearchTool):
    """Real Serper.dev search implementation."""

    SERPER_API_URL = "https://google.serper.dev/search"
    DEFAULT_TIMEOUT = 10.0

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("SERPER_API_KEY")
        if not self.api_key:
            raise ValueError(
                "SERPER_API_KEY environment variable must be set to use SerperSearchTool"
            )

    async def search(
        self,
        query: str,
        num_results: int = 10,
        site_filter: Optional[str] = None,
        recency_days: Optional[int] = None,
    ) -> list[SearchResult]:
        """Execute a web search using Serper.dev API.

        Args:
            query: Search query string
            num_results: Number of results to return (1-100)
            site_filter: Optional domain to filter results (e.g., "docs.python.org")
            recency_days: Optional filter for recent results (not supported by Serper)

        Returns:
            List of SearchResult objects with real URLs
        """
        # Build search query with site filter
        search_query = query
        if site_filter:
            search_query = f"site:{site_filter} {query}"

        # Prepare API request
        headers = {
            "X-API-KEY": self.api_key,
            "Content-Type": "application/json",
        }

        payload = {
            "q": search_query,
            "num": min(num_results, 100),  # Serper max is 100
        }

        try:
            async with httpx.AsyncClient(timeout=self.DEFAULT_TIMEOUT) as client:
                response = await client.post(
                    self.SERPER_API_URL, headers=headers, json=payload
                )
                response.raise_for_status()
                data = response.json()

                # Parse results
                results = []
                if "organic" in data:
                    for item in data["organic"][:num_results]:
                        # Extract source domain from URL
                        url = item.get("link", "")
                        source_domain = self._extract_domain(url)

                        results.append(
                            SearchResult(
                                url=url,
                                title=item.get("title", ""),
                                snippet=item.get("snippet", ""),
                                source_domain=source_domain,
                            )
                        )

                # Include answer box if available
                if "answerBox" in data and len(results) < num_results:
                    answer = data["answerBox"]
                    url = answer.get("link", "")
                    source_domain = self._extract_domain(url)
                    results.insert(
                        0,
                        SearchResult(
                            url=url,
                            title=answer.get("title", ""),
                            snippet=answer.get("snippet", answer.get("answer", "")),
                            source_domain=source_domain,
                        ),
                    )

                return results

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                raise ValueError("Invalid Serper API key") from e
            elif e.response.status_code == 429:
                raise RuntimeError("Serper API rate limit exceeded") from e
            else:
                raise RuntimeError(
                    f"Serper API returned status {e.response.status_code}: {e.response.text}"
                ) from e

        except httpx.TimeoutException:
            raise RuntimeError("Serper API request timed out") from None

        except httpx.RequestError as e:
            raise RuntimeError(f"Failed to connect to Serper API: {e}") from e

        except Exception as e:
            raise RuntimeError(f"Unexpected error during Serper search: {e}") from e

    def _extract_domain(self, url: str) -> str:
        """Extract domain from URL."""
        try:
            from urllib.parse import urlparse

            parsed = urlparse(url)
            return parsed.netloc or "unknown"
        except Exception:
            return "unknown"
