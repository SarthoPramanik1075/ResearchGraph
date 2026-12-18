"""The shape of the data extracted from one paper.

There are two versions of each record:

- ``ExtractedItem`` is what the LLM returns. It has no "verified" field, so the
  LLM cannot claim that its own quote is real.
- ``CheckedItem`` is what we store, after our code has searched the PDF text.

The descriptions below are part of the JSON Schema sent to the LLM, so changing
them can change the results. Increase SCHEMA_VERSION when you do.
"""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = "1"


class ExtractedItem(BaseModel):
    """One claim about the paper, with the text that supports it."""

    model_config = ConfigDict(extra="forbid")

    value: str = Field(
        description="The extracted information: a short name, or one plain sentence."
    )
    quote: str = Field(
        description=(
            "The text in the paper that supports the value, copied exactly. "
            "Use one continuous passage, usually a full sentence. "
            "Do not shorten it, fix it or join separate passages."
        )
    )
    page: int = Field(
        description=(
            "The page the quote starts on, counting the first page of the PDF as 1. "
            "Ignore page numbers printed on the paper."
        )
    )
    section: str | None = Field(
        description="The heading of the section containing the quote, or null if unclear."
    )


class _PaperFields[Item](BaseModel):
    """The eight fields. An empty list means the paper does not state it."""

    model_config = ConfigDict(extra="forbid")

    research_problem: list[Item] = Field(description="The problem or question the paper addresses.")
    method: list[Item] = Field(
        description="The main approach the authors propose or use to address the problem."
    )
    models: list[Item] = Field(
        description=(
            "Names of models or architectures that the authors propose, train or evaluate. "
            "Leave out models that are only mentioned as related work."
        )
    )
    datasets: list[Item] = Field(
        description="Names of datasets or benchmarks used for training or evaluation."
    )
    metrics: list[Item] = Field(
        description="Names of the evaluation metrics used, without the scores."
    )
    findings: list[Item] = Field(
        description="The main results or conclusions reported by the authors."
    )
    limitations: list[Item] = Field(
        description="Limitations that the authors state about their own work."
    )
    future_work: list[Item] = Field(
        description="Future work that the authors say they plan or suggest."
    )


class PaperExtraction(_PaperFields[ExtractedItem]):
    """Everything the LLM extracted from one paper."""


class QuoteProblem(StrEnum):
    """Why a quote could not be verified."""

    TOO_SHORT = "too_short"
    NOT_FOUND = "not_found"


class CheckedItem(ExtractedItem):
    """An extracted item after our code has looked for its quote in the PDF."""

    verified: bool = Field(
        description="True only if the quote is in the PDF. It does not prove the value is right."
    )
    problem: QuoteProblem | None = None
    page_corrected: bool = Field(
        default=False,
        description="True if the quote was found on a different page than the LLM said.",
    )


class CheckedExtraction(_PaperFields[CheckedItem]):
    """Everything extracted from one paper, with each quote checked."""


FIELD_NAMES: tuple[str, ...] = tuple(PaperExtraction.model_fields)
