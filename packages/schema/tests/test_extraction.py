import pytest
from pydantic import ValidationError
from researchgraph_schema import FIELD_NAMES, CheckedExtraction, ExtractedItem, PaperExtraction
from researchgraph_schema.export import SCHEMA_PATH, schema_json

ITEM = {"value": "BLEU", "quote": "We report BLEU scores.", "page": 1, "section": None}


def test_has_the_eight_planned_fields():
    assert FIELD_NAMES == (
        "research_problem",
        "method",
        "models",
        "datasets",
        "metrics",
        "findings",
        "limitations",
        "future_work",
    )
    assert tuple(CheckedExtraction.model_fields) == FIELD_NAMES


def test_an_empty_paper_is_valid():
    PaperExtraction.model_validate({name: [] for name in FIELD_NAMES})


def test_a_missing_field_is_rejected():
    with pytest.raises(ValidationError):
        PaperExtraction.model_validate({name: [] for name in FIELD_NAMES[1:]})


def test_the_llm_cannot_mark_its_own_quote_as_verified():
    with pytest.raises(ValidationError):
        ExtractedItem.model_validate(ITEM | {"verified": True})
    assert "verified" not in schema_json()


def test_every_item_needs_a_quote():
    with pytest.raises(ValidationError):
        ExtractedItem.model_validate({k: v for k, v in ITEM.items() if k != "quote"})


def test_schema_file_is_up_to_date():
    expected = schema_json()
    actual = SCHEMA_PATH.read_text(encoding="utf-8")
    assert actual == expected, "Run: uv run python -m researchgraph_schema.export"
