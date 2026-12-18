import pymupdf
import pytest
from researchgraph_schema import FIELD_NAMES, PaperExtraction
from researchgraph_worker.llm import LLMError, LLMResult, LLMUnavailableError, Usage

from eval import run
from eval.run import main

SENTENCE = "We train a small network on the Example dataset."
GOLD = """
title = "An invented paper"
source = "made up for this test"
split = "{split}"
labelled_by = "person"
"""


class FakeClient:
    def __init__(self, error: str | None = None):
        self.settings = {"model": "claude-opus-5-5", "effort": "medium", "max_tokens": 1000}
        self.error = error
        self.paid_calls = 0

    def count_tokens(self, system, text, schema):
        return 500

    def ask(self, system, text, schema):
        self.paid_calls += 1
        if self.error:
            raise LLMError(self.error, Usage(500, 1000))
        item = {"value": "Example", "page": 1, "section": None}
        fields = {name: [] for name in FIELD_NAMES}
        fields["datasets"] = [
            item | {"quote": SENTENCE},
            item | {"quote": "This sentence is not in the paper."},
        ]
        return LLMResult(PaperExtraction.model_validate(fields), Usage(500, 200))


@pytest.fixture
def eval_dir(tmp_path):
    for folder in ("gold", "papers"):
        (tmp_path / folder).mkdir()
    for name, split in (("first", "tune"), ("second", "test")):
        (tmp_path / "gold" / f"{name}.toml").write_text(GOLD.format(split=split))
        with pymupdf.open() as document:
            document.new_page().insert_text((72, 72), SENTENCE)
            document.save(tmp_path / "papers" / f"{name}.pdf")
    return tmp_path


def test_only_estimates_without_run(eval_dir, capsys):
    client = FakeClient()
    assert main([], eval_dir, client) == 0
    assert client.paid_calls == 0
    assert "Nothing was run" in capsys.readouterr().out


def test_never_pays_twice_for_the_same_request(eval_dir, capsys):
    client = FakeClient()
    assert main(["--run"], eval_dir, client) == 0
    assert main(["--run"], eval_dir, client) == 0
    assert client.paid_calls == 1
    output = capsys.readouterr().out
    assert "first: saved result" in output
    assert "total: 1 of 2 quotes verified" in output
    assert "UNVERIFIED, not_found" in output


def test_a_changed_prompt_or_setting_needs_a_new_result(eval_dir, monkeypatch):
    client = FakeClient()
    main(["--run"], eval_dir, client)
    client.settings = client.settings | {"effort": "high"}
    main(["--run"], eval_dir, client)
    monkeypatch.setattr(run, "SYSTEM_PROMPT", "another prompt")
    main(["--run"], eval_dir, client)
    assert client.paid_calls == 3


def test_failures_are_saved_and_retried_only_on_request(eval_dir, capsys):
    client = FakeClient(error="stopped early: max_tokens")
    assert main(["--run"], eval_dir, client) == 1
    assert main(["--run"], eval_dir, client) == 1
    assert client.paid_calls == 1
    assert "FAILED: stopped early: max_tokens" in capsys.readouterr().out
    main(["--run", "--retry-failed"], eval_dir, client)
    assert client.paid_calls == 2


def test_test_papers_need_the_test_split(eval_dir):
    client = FakeClient()
    with pytest.raises(SystemExit):
        main(["second", "--run"], eval_dir, client)
    assert client.paid_calls == 0
    assert main(["second", "--split", "test", "--run"], eval_dir, client) == 0
    assert client.paid_calls == 1


def test_account_problems_are_reported_and_not_saved(eval_dir, capsys):
    class NoCredit(FakeClient):
        def ask(self, system, text, schema):
            raise LLMUnavailableError("no credit")

        count_tokens = ask

    assert main([], eval_dir, NoCredit()) == 1
    assert main(["--run"], eval_dir, NoCredit()) == 1
    assert capsys.readouterr().out.count("no credit") == 2
    assert list((eval_dir / "cache").iterdir()) == []


def test_a_missing_key_is_explained(eval_dir, capsys, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert main([], eval_dir) == 1
    assert "GEMINI_API_KEY is not set" in capsys.readouterr().out


def test_cost_uses_both_prices():
    assert run.cost("claude-opus-5-5", 1_000_000, 100_000) == pytest.approx(6.0)
