"""OpenAI LLM tool implementation with streaming and token tracking."""

import os
import asyncio
from typing import Optional

from openai import AsyncOpenAI, APIError, RateLimitError, APIConnectionError
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

from src.tools.interfaces import LLMRequest, LLMResponse, LLMTool


class OpenAILLMTool(LLMTool):
    """Real OpenAI LLM tool with API integration."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gpt-4o",
        base_url: Optional[str] = None,
    ):
        """
        Initialize OpenAI LLM tool.

        Args:
            api_key: OpenAI API key (defaults to OPENAI_API_KEY env var)
            model: Model to use (default: gpt-4o)
            base_url: Optional base URL for API requests
        """
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError(
                "OpenAI API key not provided. Set OPENAI_API_KEY environment variable "
                "or pass api_key parameter."
            )

        self.model = model
        self.client = AsyncOpenAI(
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
        Generate a completion using OpenAI API.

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
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        if request.user_prompt:
            messages.append({"role": "user", "content": request.user_prompt})

        # Prepare completion parameters
        completion_params = {
            "model": self.model,
            "messages": messages,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }

        # Add JSON mode if response format is specified
        if request.response_format and request.response_format.get("type") == "json_object":
            completion_params["response_format"] = {"type": "json_object"}

        try:
            # Make the API call
            response = await self.client.chat.completions.create(**completion_params)

            # Extract response data
            choice = response.choices[0]
            content = choice.message.content or ""
            finish_reason = choice.finish_reason or "unknown"

            # Get token usage
            usage = response.usage
            input_tokens = usage.prompt_tokens if usage else 0
            output_tokens = usage.completion_tokens if usage else 0

            return LLMResponse(
                content=content,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                model=response.model,
                finish_reason=finish_reason,
            )

        except RateLimitError as e:
            # Log rate limit error with retry info
            print(f"OpenAI rate limit hit: {e}. Will retry with exponential backoff.")
            raise

        except APIConnectionError as e:
            # Log connection error
            print(f"OpenAI connection error: {e}. Will retry with exponential backoff.")
            raise

        except APIError as e:
            # Don't retry on other API errors (auth, invalid request, etc.)
            print(f"OpenAI API error: {e}")
            raise

        except Exception as e:
            # Catch any other unexpected errors
            print(f"Unexpected error in OpenAI completion: {e}")
            raise APIError(f"Unexpected error: {e}")

    async def complete_stream(self, request: LLMRequest):
        """
        Stream a completion from OpenAI API.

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
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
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

        try:
            stream = await self.client.chat.completions.create(**completion_params)

            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content

        except Exception as e:
            print(f"Error in OpenAI stream: {e}")
            raise APIError(f"Streaming error: {e}")
