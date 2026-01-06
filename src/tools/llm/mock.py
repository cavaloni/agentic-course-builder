from src.tools.interfaces import LLMRequest, LLMResponse, LLMTool


class MockLLMTool(LLMTool):
    """Deterministic mock LLM tool for testing."""

    async def complete(self, request: LLMRequest) -> LLMResponse:
        return LLMResponse(
            content=f"MOCK_RESPONSE: {request.user_prompt[:100]}",
            input_tokens=50,
            output_tokens=50,
            model="mock-llm",
            finish_reason="stop",
        )
