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

# Can be changed in .env (GEMINI_MODEL) when this model is overloaded; results are cached per
# model, so a different one is measured again by eval/.
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
THINKING = "medium"
# The limit for thinking and answer together.
MAX_TOKENS = 32_000

HTTP_OPTIONS = types.HttpOptions(
    # A paper's answer takes one to three minutes. Longer means the service is stuck.
    timeout=300_000,  # milliseconds
    # No automatic retries: each attempt can count towards the daily limit, and a busy
    # service is tried again later by the worker's queue.
    retry_options=types.HttpRetryOptions(attempts=1),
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
        # generate_content answers "503 busy" at once when the free tier is overloaded;
        # the interactions call we used before waited the full timeout (2026-12-27).
        # It keeps nothing for later conversations.
        try:
            answer = self._client.models.generate_content(
                model=MODEL,
                contents=text,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    response_mime_type="application/json",
                    response_json_schema=schema.model_json_schema(),
                    thinking_config=types.ThinkingConfig(thinking_level=THINKING),
                    max_output_tokens=MAX_TOKENS,
                ),
            )
        except API_ERRORS as error:
            code = getattr(error, "code", None) or getattr(error, "status_code", None)
            raise LLMUnavailableError(str(error), limit_reached=code == 429) from error

        used = answer.usage_metadata
        usage = Usage(
            (used and used.prompt_token_count) or 0,
            ((used and used.candidates_token_count) or 0)
            + ((used and used.thoughts_token_count) or 0),
        )
        # Check this before reading the answer, which may be empty or incomplete.
        candidate = answer.candidates[0] if answer.candidates else None
        finish = candidate.finish_reason if candidate else None
        if finish != types.FinishReason.STOP:
            name = finish.name if finish else "no answer"
            raise LLMError(f"stopped early: {name}", usage)
        try:
            return LLMResult(schema.model_validate_json(answer.text or ""), usage)
        except ValidationError as error:
            raise LLMError(f"answer does not fit the schema: {error}", usage) from error
