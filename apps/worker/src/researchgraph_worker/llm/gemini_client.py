"""Gemini, through the official Google Gen AI SDK.

On the free tier, Google uses what we send to improve its products. Send only
public papers, never a PDF that a user uploaded.
"""

import json
import os

import httpx2
from google import genai
from google.genai import _interactions, errors, types
from pydantic import BaseModel, ValidationError

from researchgraph_worker.llm.base import LLMError, LLMResult, LLMUnavailableError, Usage

MODEL = "gemini-3.8-flash"
THINKING = "medium"
# The limit for thinking and answer together.
MAX_TOKENS = 32_000

HTTP_OPTIONS = types.HttpOptions(
    timeout=600_000,  # milliseconds
    # Few attempts, because each one can count towards the daily limit.
    retry_options=types.HttpRetryOptions(attempts=3),
)
# The SDK has separate errors for its older and newer functions, and passes on
# some network errors unchanged. The newer ones are only in a private module.
API_ERRORS = (errors.APIError, _interactions.APIError, httpx2.HTTPError)


class GeminiClient:
    def __init__(self, client: genai.Client | None = None):
        if client is None:
            key = os.environ.get("GEMINI_API_KEY")
            if not key:
                raise LLMUnavailableError("GEMINI_API_KEY is not set. Add it to .env.")
            client = genai.Client(api_key=key, http_options=HTTP_OPTIONS)
        self._client = client
        self.settings: dict[str, str | int] = {
            "model": MODEL,
            "thinking": THINKING,
            "max_tokens": MAX_TOKENS,
        }

    def count_tokens[Data: BaseModel](self, system: str, text: str, schema: type[Data]) -> int:
        # Gemini counts plain text only, so this is close to the billed number but not exact.
        contents = "\n".join([system, text, json.dumps(schema.model_json_schema())])
        try:
            response = self._client.models.count_tokens(model=MODEL, contents=contents)
        except API_ERRORS as error:
            raise LLMUnavailableError(str(error)) from error
        if response.total_tokens is None:
            raise LLMUnavailableError("Gemini returned no token count")
        return response.total_tokens

    def ask[Data: BaseModel](self, system: str, text: str, schema: type[Data]) -> LLMResult[Data]:
        try:
            answer = self._client.interactions.create(
                model=MODEL,
                system_instruction=system,
                input=text,
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": schema.model_json_schema(),
                },
                generation_config={"max_output_tokens": MAX_TOKENS, "thinking_level": THINKING},
                # Do not keep the request for later conversations.
                store=False,
                # One request per paper. A cut-off answer is an error, not a second request.
                automatic_continuation=False,
            )
        except API_ERRORS as error:
            raise LLMUnavailableError(str(error)) from error

        used = answer.usage
        usage = Usage(
            (used and used.total_input_tokens) or 0,
            ((used and used.total_output_tokens) or 0)
            + ((used and used.total_thought_tokens) or 0),
        )
        # Check this before reading the answer, which may be empty or incomplete.
        if answer.status != "completed":
            details = "".join(f", {error.message}" for error in answer.errors or [])
            raise LLMError(f"stopped early: {answer.status}{details}", usage)
        try:
            return LLMResult(schema.model_validate_json(answer.output_text or ""), usage)
        except ValidationError as error:
            raise LLMError(f"answer does not fit the schema: {error}", usage) from error
