import os
from typing import Optional

import httpx

from src.tools.interfaces import SearchResult, SearchTool


class BraveSearchTool(SearchTool):
    """Real Brave Search API implementation."""

    BRAVE_API_URL = "https://api.search.brave.com/res/v1/web/search"
    DEFAULT_TIMEOUT = 10.0

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("BRAVE_API_KEY")
        if not self.api_key:
            raise ValueError(
                "BRAVE_API_KEY environment variable must be set to use BraveSearchTool"
            )

    async def search(
        self,
        query: str,
        num_results: int = 10,
        site_filter: Optional[str] = None,
        recency_days: Optional[int] = None,
    ) -> list[SearchResult]:
        """Execute a web search using Brave Search API.

        Args:
            query: Search query string
            num_results: Number of results to return (1-20)
            site_filter: Optional domain to filter results
            recency_days: Optional filter for recent results

        Returns:
            List of SearchResult objects with real URLs
        """
        # Build search query with site filter
        search_query = query
        if site_filter:
            search_query = f"site:{site_filter} {query}"

        # Prepare API request parameters
        params = {
            "q": search_query,
            "count": min(num_results, 20),  # Brave max is 20 per request
        }

        # Add recency filter if specified
        if recency_days:
            # Brave supports "freshness" parameter: pd (past day), pw (past week), pm (past month)
            if recency_days <= 1:
                params["freshness"] = "pd"
            elif recency_days <= 7:
                params["freshness"] = "pw"
            elif recency_days <= 30:
                params["freshness"] = "pm"

        headers = {
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
            "X-Subscription-Token": self.api_key,
        }

        try:
            async with httpx.AsyncClient(timeout=self.DEFAULT_TIMEOUT) as client:
                response = await client.get(
                    self.BRAVE_API_URL, headers=headers, params=params
                )
                response.raise_for_status()
                data = response.json()

                # Parse web results
                results = []
                if "web" in data and "results" in data["web"]:
                    for item in data["web"]["results"][:num_results]:
                        url = item.get("url", "")
                        source_domain = self._extract_domain(url)

                        # Use title and description; fallback to URL if title missing
                        title = item.get("title", "") or url
                        description = item.get("description", "")

                        results.append(
                            SearchResult(
                                url=url,
                                title=title,
                                snippet=description,
                                source_domain=source_domain,
                            )
                        )

                return results

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                raise ValueError("Invalid Brave API key") from e
            elif e.response.status_code == 429:
                raise RuntimeError("Brave API rate limit exceeded") from e
            elif e.response.status_code == 403:
                raise ValueError(
                    "Brave API access forbidden. Check your API key and permissions."
                ) from e
            else:
                raise RuntimeError(
                    f"Brave API returned status {e.response.status_code}: {e.response.text}"
                ) from e

        except httpx.TimeoutException:
            raise RuntimeError("Brave API request timed out") from None

        except httpx.RequestError as e:
            raise RuntimeError(f"Failed to connect to Brave API: {e}") from e

        except Exception as e:
            raise RuntimeError(f"Unexpected error during Brave search: {e}") from e

    def _extract_domain(self, url: str) -> str:
        """Extract domain from URL."""
        try:
            from urllib.parse import urlparse

            parsed = urlparse(url)
            return parsed.netloc or "unknown"
        except Exception:
            return "unknown"
