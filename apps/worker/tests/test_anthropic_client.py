import json

import anthropic
import httpx2
import pytest
from pydantic import BaseModel
from researchgraph_worker.llm import LLMError, LLMUnavailableError, Usage
from researchgraph_worker.llm.anthropic_client import MAX_TOKENS, MODEL, AnthropicClient


class Answer(BaseModel):
    name: str


def make_client(text: str, stop_reason: str = "end_turn"):
    """The real SDK with a fake network, so the request itself is tested too."""
    requests = []
    events = [
        {
            "type": "message_start",
            "message": {
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "model": MODEL,
                "content": [],
                "stop_reason": None,
                "stop_sequence": None,
                "usage": {"input_tokens": 100, "output_tokens": 1},
            },
        },
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": text}},
        {"type": "content_block_stop", "index": 0},
        {
            "type": "message_delta",
            "delta": {"stop_reason": stop_reason, "stop_sequence": None},
            "usage": {"output_tokens": 20},
        },
        {"type": "message_stop"},
    ]
    body = "".join(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in events)

    def handle(request: httpx2.Request) -> httpx2.Response:
        requests.append((request.url.path, json.loads(request.content)))
        if request.url.path.endswith("count_tokens"):
            return httpx2.Response(200, json={"input_tokens": 123})
        return httpx2.Response(200, text=body, headers={"content-type": "text/event-stream"})

    http_client = anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handle))
    sdk = anthropic.Anthropic(api_key="not-a-real-key", http_client=http_client)
    return AnthropicClient(sdk), requests


def test_returns_the_answer_and_its_usage():
    client, requests = make_client('{"name": "ResNet"}')
    result = client.ask("system", "paper", Answer)
    assert result.data == Answer(name="ResNet")
    assert result.usage == Usage(input_tokens=100, output_tokens=20)

    path, request = requests[0]
    assert path == "/v1/messages"
    assert request["model"] == MODEL
    assert request["max_tokens"] == MAX_TOKENS
    assert request["output_config"]["effort"] == "medium"
    assert request["output_config"]["format"]["schema"]["required"] == ["name"]


@pytest.mark.parametrize("stop_reason", ["max_tokens", "refusal"])
def test_unfinished_answers_are_errors_with_usage(stop_reason):
    client, _ = make_client('{"name": "Res', stop_reason)
    with pytest.raises(LLMError, match=stop_reason) as caught:
        client.ask("system", "paper", Answer)
    assert caught.value.usage == Usage(input_tokens=100, output_tokens=20)


def test_answer_that_does_not_fit_the_schema_is_an_error():
    client, _ = make_client('{"title": "ResNet"}')
    with pytest.raises(LLMError, match="does not fit the schema"):
        client.ask("system", "paper", Answer)


def test_counting_tokens_does_not_run_the_model():
    client, requests = make_client("")
    assert client.count_tokens("system", "paper", Answer) == 123
    assert [path for path, _ in requests] == ["/v1/messages/count_tokens"]


def test_api_problems_are_reported_as_unavailable():
    def refuse(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(400, json={"error": {"message": "credit balance is too low"}})

    http_client = anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(refuse))
    client = AnthropicClient(anthropic.Anthropic(api_key="not-a-real-key", http_client=http_client))
    for call in (client.ask, client.count_tokens):
        with pytest.raises(LLMUnavailableError, match="credit balance"):
            call("system", "paper", Answer)
