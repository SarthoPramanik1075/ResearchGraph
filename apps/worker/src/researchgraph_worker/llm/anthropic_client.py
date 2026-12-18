"""Claude, through the official Anthropic SDK."""

from typing import Any

import anthropic
from pydantic import BaseModel, ValidationError

from researchgraph_worker.llm.base import LLMError, LLMResult, LLMUnavailableError, Usage

MODEL = "claude-opus-5-5"
EFFORT = "medium"
# The limit for thinking and answer together. Only the tokens used are billed.
MAX_TOKENS = 32_000


class AnthropicClient:
    def __init__(self, client: anthropic.Anthropic | None = None):
        # Without arguments, the SDK finds ANTHROPIC_API_KEY or an `ant auth login`.
        self._client = client or anthropic.Anthropic()
        self.settings: dict[str, str | int] = {
            "model": MODEL,
            "effort": EFFORT,
            "max_tokens": MAX_TOKENS,
        }

    def _request(self, system: str, text: str, schema: type[BaseModel]) -> dict[str, Any]:
        return {
            "model": MODEL,
            "system": system,
            "messages": [{"role": "user", "content": text}],
            "output_config": {
                "effort": EFFORT,
                "format": {"type": "json_schema", "schema": anthropic.transform_schema(schema)},
            },
        }

    def count_tokens[Data: BaseModel](self, system: str, text: str, schema: type[Data]) -> int:
        request = self._request(system, text, schema)
        try:
            return self._client.messages.count_tokens(**request).input_tokens
        except anthropic.APIError as error:
            raise LLMUnavailableError(str(error)) from error

    def ask[Data: BaseModel](self, system: str, text: str, schema: type[Data]) -> LLMResult[Data]:
        # Streaming keeps the connection alive during long answers.
        request = self._request(system, text, schema)
        try:
            with self._client.messages.stream(**request, max_tokens=MAX_TOKENS) as stream:
                message = stream.get_final_message()
        except anthropic.APIError as error:
            raise LLMUnavailableError(str(error)) from error

        usage = Usage(message.usage.input_tokens, message.usage.output_tokens)
        # Check this before reading the answer: a refused or cut-off answer may
        # be empty or incomplete.
        if message.stop_reason != "end_turn":
            raise LLMError(f"stopped early: {message.stop_reason}", usage)

        answer = "".join(block.text for block in message.content if block.type == "text")
        try:
            return LLMResult(schema.model_validate_json(answer), usage)
        except ValidationError as error:
            raise LLMError(f"answer does not fit the schema: {error}", usage) from error
