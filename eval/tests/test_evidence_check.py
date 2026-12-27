import pymupdf
from researchgraph_schema import FIELD_NAMES, PaperExtraction
from researchgraph_worker.llm import LLMResult, LLMUnavailableError, Usage

from eval.evidence_check import report, run

PAGE = "We train ResNet-50 on the Example dataset.\nTable 2: Top-1 accuracy\nViT-B 81.0"


class FakeClient:
    def __init__(self, error=None):
        self.settings = {"model": "fake"}
        self.calls = 0
        self.error = error

    def count_tokens(self, system, text, schema):
        return 500

    def ask(self, system, text, schema):
        self.calls += 1
        if self.error:
            raise self.error
        fields = {name: [] for name in FIELD_NAMES}
        fields["models"] = [
            # In a sentence; only in a table; invented.
            {"value": "ResNet-50", "quote": "We train ResNet-50 on the Example dataset.",
             "page": 1, "section": None},
            {"value": "ViT-B", "quote": "ViT-B is our second model here", "page": 1,
             "section": None},
            {"value": "GhostNet", "quote": "We also use GhostNet in every test", "page": 1,
             "section": None},
        ]  # fmt: skip
        return LLMResult(PaperExtraction.model_validate(fields), Usage(500, 50))


def paper_dir(tmp_path):
    (tmp_path / "papers").mkdir()
    with pymupdf.open() as document:
        document.new_page().insert_text((72, 72), PAGE)
        document.save(tmp_path / "papers" / "one.pdf")
    return tmp_path


def test_run_once_then_report_the_badges(tmp_path, capsys):
    eval_dir = paper_dir(tmp_path)
    client = FakeClient()
    assert run(eval_dir, client, ["one"]) == 0
    assert run(eval_dir, client, ["one"]) == 0
    assert client.calls == 1  # the second run used the saved result

    report(eval_dir, client, ["one"], show=True)
    out = capsys.readouterr().out
    assert "one                  3       33%     33%         33%        500      50" in out
    assert "'GhostNet'" in out  # listed as unverified
    assert "'ResNet-50'" not in out.split("field")[0].split("one")[-1]


def test_run_stops_at_the_daily_limit(tmp_path, capsys):
    eval_dir = paper_dir(tmp_path)
    client = FakeClient(LLMUnavailableError("429", limit_reached=True))
    assert run(eval_dir, client, ["one", "one"]) == 1
    assert client.calls == 1
    assert "daily limit" in capsys.readouterr().out
