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


def make_client(text: str = "", status: str = "completed", http_status: int = 200):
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
            "id": "1",
            "status": status,
            "steps": [{"type": "model_output", "content": [{"type": "text", "text": text}]}],
            "usage": {
                "total_input_tokens": 100,
                "total_output_tokens": 20,
                "total_thought_tokens": 5,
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
    assert path.endswith("/interactions")
    assert request["model"] == MODEL
    assert request["system_instruction"] == "system"
    assert request["input"] == "paper"
    assert request["store"] is False
    assert request["generation_config"]["max_output_tokens"] == MAX_TOKENS
    assert request["generation_config"]["thinking_level"] == "medium"
    assert request["response_format"]["schema"]["required"] == ["name"]


@pytest.mark.parametrize("status", ["incomplete", "failed", "requires_continuation"])
@pytest.mark.filterwarnings("ignore:Interaction stopped")
def test_unfinished_answers_are_errors_with_usage(status):
    client, requests = make_client('{"name": "Res', status)
    with pytest.raises(LLMError, match=status) as caught:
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


def test_counting_tokens_does_not_run_the_model():
    client, requests = make_client()
    assert client.count_tokens("system", "paper", Answer) == 123
    assert [path.rsplit(":")[-1] for path, _ in requests] == ["countTokens"]
