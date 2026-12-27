"""What the rest of the code knows about LLMs.

Only the files in this folder may import a provider's SDK. To change provider,
write another class with the same methods as LLMClient.
"""

from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    # Includes the tokens the model used for thinking, which are billed too.
    output_tokens: int


@dataclass(frozen=True)
class LLMResult[Data: BaseModel]:
    data: Data
    usage: Usage


class LLMError(Exception):
    """The model answered, but the answer cannot be used. It still cost tokens."""

    def __init__(self, reason: str, usage: Usage):
        super().__init__(reason)
        self.reason = reason
        self.usage = usage


class LLMUnavailableError(Exception):
    """No answer came back, for example because of a wrong key, a limit or the network.

    It says nothing about the paper, so the same request can be tried again later.
    limit_reached: the service said its usage limit is used up (HTTP 429), so trying again
    before the limit resets is pointless.
    """

    def __init__(self, message: str, limit_reached: bool = False):
        super().__init__(message)
        self.limit_reached = limit_reached


class LLMClient(Protocol):
    # Everything that can change an answer, so that results can be cached.
    settings: dict[str, str | int]

    def count_tokens[Data: BaseModel](self, system: str, text: str, schema: type[Data]) -> int:
        """Counts the input tokens of a request without running it."""
        ...

    def ask[Data: BaseModel](self, system: str, text: str, schema: type[Data]) -> LLMResult[Data]:
        """Sends one request and returns an answer that fits the schema."""
        ...
