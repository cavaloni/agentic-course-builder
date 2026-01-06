"""Anthropic LLM tool implementation with streaming and token tracking."""

import os
import json
from typing import Optional

from anthropic import AsyncAnthropic, APIError, RateLimitError, APIConnectionError
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

from src.tools.interfaces import LLMRequest, LLMResponse, LLMTool


class AnthropicLLMTool(LLMTool):
    """Real Anthropic LLM tool with API integration."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "claude-3-5-sonnet-20241022",
        base_url: Optional[str] = None,
    ):
        """
        Initialize Anthropic LLM tool.

        Args:
            api_key: Anthropic API key (defaults to ANTHROPIC_API_KEY env var)
            model: Model to use (default: claude-3-5-sonnet-20241022)
            base_url: Optional base URL for API requests
        """
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError(
                "Anthropic API key not provided. Set ANTHROPIC_API_KEY environment variable "
                "or pass api_key parameter."
            )

        self.model = model
        self.client = AsyncAnthropic(
            api_key=self.api_key,
            base_url=base_url,
            max_retries=0,  # We handle retries ourselves with tenacity
        )

    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=2, max=60),
        retry=retry_if_exception_type((RateLimitError, APIConnectionError)),
        reraise=True,
    )
    async def complete(self, request: LLMRequest) -> LLMResponse:
        """
        Generate a completion using Anthropic API.

        Args:
            request: LLM request with prompts and parameters

        Returns:
            LLMResponse with content and token usage

        Raises:
            APIError: If the API request fails after retries
            ValueError: If request parameters are invalid
        """
        if not request.system_prompt and not request.user_prompt:
            raise ValueError("At least one of system_prompt or user_prompt must be provided")

        # Build messages
        messages = []
        if request.user_prompt:
            messages.append({"role": "user", "content": request.user_prompt})

        # Prepare completion parameters
        completion_params = {
            "model": self.model,
            "messages": messages,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }

        # Add system prompt if provided
        if request.system_prompt:
            completion_params["system"] = request.system_prompt

        # Handle JSON mode for Anthropic
        if request.response_format and request.response_format.get("type") == "json_object":
            # Anthropic doesn't have native JSON mode, so we instruct in the prompt
            if "system" in completion_params:
                completion_params["system"] += "\n\nResponse must be valid JSON."
            else:
                completion_params["system"] = "Response must be valid JSON."

        try:
            # Make the API call
            response = await self.client.messages.create(**completion_params)

            # Extract response data
            content = response.content[0].text if response.content else ""
            stop_reason = response.stop_reason or "unknown"

            # Get token usage
            input_tokens = response.usage.input_tokens
            output_tokens = response.usage.output_tokens

            return LLMResponse(
                content=content,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                model=response.model,
                finish_reason=stop_reason,
            )

        except RateLimitError as e:
            # Log rate limit error with retry info
            print(f"Anthropic rate limit hit: {e}. Will retry with exponential backoff.")
            raise

        except APIConnectionError as e:
            # Log connection error
            print(f"Anthropic connection error: {e}. Will retry with exponential backoff.")
            raise

        except APIError as e:
            # Don't retry on other API errors (auth, invalid request, etc.)
            print(f"Anthropic API error: {e}")
            raise

        except Exception as e:
            # Catch any other unexpected errors
            print(f"Unexpected error in Anthropic completion: {e}")
            raise APIError(f"Unexpected error: {e}")

    async def complete_stream(self, request: LLMRequest):
        """
        Stream a completion from Anthropic API.

        Args:
            request: LLM request with prompts and parameters

        Yields:
            Chunks of content as they arrive

        Raises:
            APIError: If the API request fails
        """
        if not request.system_prompt and not request.user_prompt:
            raise ValueError("At least one of system_prompt or user_prompt must be provided")

        # Build messages
        messages = []
        if request.user_prompt:
            messages.append({"role": "user", "content": request.user_prompt})

        # Prepare completion parameters
        completion_params = {
            "model": self.model,
            "messages": messages,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "stream": True,
        }

        # Add system prompt if provided
        if request.system_prompt:
            completion_params["system"] = request.system_prompt

        try:
            with await self.client.messages.stream(**completion_params) as stream:
                async for text in stream.text_stream:
                    yield text

        except Exception as e:
            print(f"Error in Anthropic stream: {e}")
            raise APIError(f"Streaming error: {e}")
