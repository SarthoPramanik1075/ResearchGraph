import json

import httpx2
import pytest
from google import genai
from google.genai import types
from pydantic import BaseModel
from researchgraph_worker.llm import LLMError, LLMUnavailableError, Usage
from researchgraph_worker.llm.gemini_client import MAX_TOKENS, MODEL, GeminiClient


class Answer(BaseModel):
    name: str


def make_client(text: str = "", finish: str = "STOP", http_status: int = 200):
    """The real SDK with a fake network, so the request itself is tested too."""
    requests = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        requests.append((request.url.path, json.loads(request.content)))
        if http_status == 0:
            raise httpx2.ConnectError("no internet")
        if http_status != 200:
            error = {"code": http_status, "message": "quota reached", "status": "EXHAUSTED"}
            return httpx2.Response(http_status, json={"error": error})
        if request.url.path.endswith(":countTokens"):
            return httpx2.Response(200, json={"totalTokens": 123})
        body = {
            "candidates": [
                {"content": {"role": "model", "parts": [{"text": text}]}, "finishReason": finish}
            ],
            "usageMetadata": {
                "promptTokenCount": 100,
                "candidatesTokenCount": 20,
                "thoughtsTokenCount": 5,
            },
        }
        return httpx2.Response(200, json=body)

    options = types.HttpOptions(
        httpx_client=httpx2.Client(transport=httpx2.MockTransport(handle)),
        retry_options=types.HttpRetryOptions(attempts=1),
    )
    return GeminiClient(genai.Client(api_key="not-a-real-key", http_options=options)), requests


def test_returns_the_answer_and_its_usage():
    client, requests = make_client('{"name": "ResNet"}')
    result = client.ask("system", "paper", Answer)
    assert result.data == Answer(name="ResNet")
    # Thinking counts as output.
    assert result.usage == Usage(input_tokens=100, output_tokens=25)

    [(path, request)] = requests
    assert path.endswith(f"/models/{MODEL}:generateContent")
    assert request["systemInstruction"]["parts"] == [{"text": "system"}]
    assert request["contents"][0]["parts"] == [{"text": "paper"}]
    config = request["generationConfig"]
    assert config["maxOutputTokens"] == MAX_TOKENS
    # The SDK writes this one in snake_case; Google's API accepts both spellings.
    thinking = config["thinkingConfig"]
    assert thinking.get("thinkingLevel", thinking.get("thinking_level")) == "MEDIUM"
    assert config["responseMimeType"] == "application/json"
    assert config["responseJsonSchema"]["required"] == ["name"]


@pytest.mark.parametrize("finish", ["MAX_TOKENS", "SAFETY", "RECITATION"])
def test_unfinished_answers_are_errors_with_usage(finish):
    client, requests = make_client('{"name": "Res', finish)
    with pytest.raises(LLMError, match=finish) as caught:
        client.ask("system", "paper", Answer)
    assert caught.value.usage == Usage(input_tokens=100, output_tokens=25)
    assert len(requests) == 1


@pytest.mark.parametrize("text", ['{"title": "ResNet"}', ""])
def test_answer_that_does_not_fit_the_schema_is_an_error(text):
    client, _ = make_client(text)
    with pytest.raises(LLMError, match="does not fit the schema"):
        client.ask("system", "paper", Answer)


@pytest.mark.parametrize(("http_status", "message"), [(429, "quota reached"), (0, "no internet")])
def test_api_problems_are_reported_as_unavailable(http_status, message):
    client, _ = make_client(http_status=http_status)
    for call in (client.ask, client.count_tokens):
        with pytest.raises(LLMUnavailableError, match=message):
            call("system", "paper", Answer)


@pytest.mark.parametrize(("http_status", "limit"), [(429, True), (503, False), (0, False)])
def test_a_used_up_limit_is_told_apart_from_a_busy_service(http_status, limit):
    client, requests = make_client(http_status=http_status)
    with pytest.raises(LLMUnavailableError) as caught:
        client.ask("system", "paper", Answer)
    assert caught.value.limit_reached is limit
    assert len(requests) == 1  # no automatic retries


def test_counting_tokens_does_not_run_the_model():
    client, requests = make_client()
    assert client.count_tokens("system", "paper", Answer) == 123
    assert [path.rsplit(":")[-1] for path, _ in requests] == ["countTokens"]
