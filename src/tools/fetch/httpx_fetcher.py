import re
from typing import Optional, Tuple
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from src.tools.interfaces import FetchResult, FetchTool


class HttpxFetchTool(FetchTool):
    """Real HTTP fetch implementation using httpx."""

    DEFAULT_USER_AGENT = (
        "Mozilla/5.0 (compatible; AgenticCourseBuilder/1.0; +https://github.com/agentic-course-builder)"
    )
    METADATA_TIMEOUT = 10
    CONTENT_TIMEOUT = 30
    MAX_CONTENT_LENGTH = 1_000_000  # 1MB limit for content fetching

    def __init__(self, user_agent: Optional[str] = None):
        self.user_agent = user_agent or self.DEFAULT_USER_AGENT

    async def fetch_metadata(self, url: str, timeout_seconds: int = 10) -> FetchResult:
        """Fetch URL metadata without full content.

        Args:
            url: URL to fetch
            timeout_seconds: Request timeout in seconds

        Returns:
            FetchResult with metadata
        """
        # Validate URL format
        if not self._is_valid_url(url):
            return FetchResult(
                url=url,
                status_code=0,
                content_type=None,
                title=None,
                meta_description=None,
                is_accessible=False,
                error_message="Invalid URL format",
            )

        headers = {
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }

        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                # Use HEAD request first to check URL
                try:
                    head_response = await client.head(url, headers=headers, follow_redirects=True)
                    status_code = head_response.status_code

                    # Some servers don't support HEAD, fall back to GET
                    if status_code == 405 or status_code == 501:
                        head_response = await client.get(
                            url,
                            headers=headers,
                            follow_redirects=True,
                            timeout=timeout_seconds,
                        )
                        status_code = head_response.status_code
                except httpx.HTTPStatusError:
                    # HEAD failed, try GET
                    head_response = await client.get(
                        url,
                        headers=headers,
                        follow_redirects=True,
                        timeout=timeout_seconds,
                    )
                    status_code = head_response.status_code

                # Check if status indicates failure
                if status_code >= 400:
                    return FetchResult(
                        url=url,
                        status_code=status_code,
                        content_type=head_response.headers.get("content-type"),
                        title=None,
                        meta_description=None,
                        is_accessible=False,
                        error_message=f"HTTP {status_code}: {self._get_status_message(status_code)}",
                    )

                # Get content type
                content_type = head_response.headers.get("content-type", "")
                content_type = content_type.split(";")[0].strip() if content_type else None

                # For metadata, we need to GET the page to extract title/description
                if content_type and content_type.startswith("text/html"):
                    try:
                        get_response = await client.get(
                            url,
                            headers=headers,
                            follow_redirects=True,
                            timeout=timeout_seconds,
                        )

                        if get_response.status_code == 200:
                            html = get_response.text
                            title, meta_description = self._extract_metadata(html)
                        else:
                            title = None
                            meta_description = None
                    except Exception:
                        title = None
                        meta_description = None
                else:
                    title = None
                    meta_description = None

                return FetchResult(
                    url=url,
                    status_code=status_code,
                    content_type=content_type,
                    title=title,
                    meta_description=meta_description,
                    is_accessible=status_code == 200,
                    error_message=None,
                )

        except httpx.TimeoutException:
            return FetchResult(
                url=url,
                status_code=0,
                content_type=None,
                title=None,
                meta_description=None,
                is_accessible=False,
                error_message=f"Request timed out after {timeout_seconds} seconds",
            )

        except httpx.RequestError as e:
            return FetchResult(
                url=url,
                status_code=0,
                content_type=None,
                title=None,
                meta_description=None,
                is_accessible=False,
                error_message=f"Failed to connect: {str(e)}",
            )

        except Exception as e:
            return FetchResult(
                url=url,
                status_code=0,
                content_type=None,
                title=None,
                meta_description=None,
                is_accessible=False,
                error_message=f"Unexpected error: {str(e)}",
            )

    async def fetch_content(
        self, url: str, timeout_seconds: int = 30
    ) -> Tuple[FetchResult, Optional[str]]:
        """Fetch full content from URL.

        Args:
            url: URL to fetch
            timeout_seconds: Request timeout in seconds

        Returns:
            Tuple of (FetchResult, content_string)
        """
        # Validate URL format
        if not self._is_valid_url(url):
            return (
                FetchResult(
                    url=url,
                    status_code=0,
                    content_type=None,
                    title=None,
                    meta_description=None,
                    is_accessible=False,
                    error_message="Invalid URL format",
                ),
                None,
            )

        headers = {
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Encoding": "gzip, deflate",
        }

        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                response = await client.get(
                    url, headers=headers, follow_redirects=True, timeout=timeout_seconds
                )

                status_code = response.status_code
                content_type = response.headers.get("content-type", "")
                content_type = content_type.split(";")[0].strip() if content_type else None

                # Check for errors
                if status_code >= 400:
                    return (
                        FetchResult(
                            url=url,
                            status_code=status_code,
                            content_type=content_type,
                            title=None,
                            meta_description=None,
                            is_accessible=False,
                            error_message=f"HTTP {status_code}: {self._get_status_message(status_code)}",
                        ),
                        None,
                    )

                # Check content length
                content_length = len(response.content)
                if content_length > self.MAX_CONTENT_LENGTH:
                    return (
                        FetchResult(
                            url=url,
                            status_code=status_code,
                            content_type=content_type,
                            title=None,
                            meta_description=None,
                            is_accessible=False,
                            error_message=f"Content too large: {content_length} bytes (max {self.MAX_CONTENT_LENGTH})",
                        ),
                        None,
                    )

                # Extract metadata for HTML
                title = None
                meta_description = None

                if content_type and content_type.startswith("text/html"):
                    html = response.text
                    title, meta_description = self._extract_metadata(html)
                    content = self._extract_main_content(html)
                else:
                    # For non-HTML content, return as-is
                    content = response.text

                return (
                    FetchResult(
                        url=url,
                        status_code=status_code,
                        content_type=content_type,
                        title=title,
                        meta_description=meta_description,
                        is_accessible=status_code == 200,
                        error_message=None,
                    ),
                    content,
                )

        except httpx.TimeoutException:
            return (
                FetchResult(
                    url=url,
                    status_code=0,
                    content_type=None,
                    title=None,
                    meta_description=None,
                    is_accessible=False,
                    error_message=f"Request timed out after {timeout_seconds} seconds",
                ),
                None,
            )

        except httpx.RequestError as e:
            return (
                FetchResult(
                    url=url,
                    status_code=0,
                    content_type=None,
                    title=None,
                    meta_description=None,
                    is_accessible=False,
                    error_message=f"Failed to connect: {str(e)}",
                ),
                None,
            )

        except Exception as e:
            return (
                FetchResult(
                    url=url,
                    status_code=0,
                    content_type=None,
                    title=None,
                    meta_description=None,
                    is_accessible=False,
                    error_message=f"Unexpected error: {str(e)}",
                ),
                None,
            )

    def _is_valid_url(self, url: str) -> bool:
        """Validate URL format."""
        try:
            result = urlparse(url)
            return all([result.scheme, result.netloc]) and result.scheme in (
                "http",
                "https",
            )
        except Exception:
            return False

    def _extract_metadata(self, html: str) -> Tuple[Optional[str], Optional[str]]:
        """Extract title and meta description from HTML."""
        try:
            soup = BeautifulSoup(html, "html.parser")

            # Extract title
            title_tag = soup.find("title")
            title = title_tag.get_text().strip() if title_tag else None

            # Extract meta description
            meta_desc = soup.find("meta", attrs={"name": "description"})
            if meta_desc:
                meta_description = meta_desc.get("content", "").strip()
            else:
                # Try og:description as fallback
                og_desc = soup.find("meta", attrs={"property": "og:description"})
                meta_description = og_desc.get("content", "").strip() if og_desc else None

            return title, meta_description

        except Exception:
            return None, None

    def _extract_main_content(self, html: str) -> str:
        """Extract main content from HTML, removing scripts, styles, etc."""
        try:
            soup = BeautifulSoup(html, "html.parser")

            # Remove script and style elements
            for script in soup(["script", "style", "nav", "footer", "header"]):
                script.decompose()

            # Try to find main content area
            main_content = soup.find("main") or soup.find("article") or soup.body

            if main_content:
                text = main_content.get_text(separator="\n", strip=True)
            else:
                text = soup.get_text(separator="\n", strip=True)

            # Clean up whitespace
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            return "\n".join(lines)

        except Exception:
            # Fallback: return raw HTML if parsing fails
            return html

    def _get_status_message(self, status_code: int) -> str:
        """Get human-readable message for HTTP status code."""
        messages = {
            400: "Bad Request",
            401: "Unauthorized",
            403: "Forbidden",
            404: "Not Found",
            405: "Method Not Allowed",
            429: "Too Many Requests",
            500: "Internal Server Error",
            502: "Bad Gateway",
            503: "Service Unavailable",
            504: "Gateway Timeout",
        }
        return messages.get(status_code, "Unknown Error")
