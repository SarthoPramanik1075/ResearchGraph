import pymupdf
import pytest
from researchgraph_schema import FIELD_NAMES, PaperExtraction
from researchgraph_worker.llm import LLMResult, Usage

from eval import person_check
from eval.person_check import load_key, load_marks, mark, problems, run, score_paper

PAGE = "We train ResNet-50 on the Example dataset. Our method was only tested on images."
KEY = """
title = "An invented paper"
source = "made up for this test"
labelled_by = "person"
finished = {finished}
models = ["ResNet 50 | residual network"]
datasets = ["Example", "Other set"]
metrics = []
limitations = ["Only images were tested."]
future_work = []
"""


class FakeClient:
    def __init__(self):
        self.settings = {"model": "fake", "effort": "medium", "max_tokens": 1000}
        self.paid_calls = 0

    def count_tokens(self, system, text, schema):
        return 500

    def ask(self, system, text, schema):
        self.paid_calls += 1
        fields = {name: [] for name in FIELD_NAMES}
        fields["models"] = [
            {"value": "ResNet-50", "quote": "We train ResNet-50 on", "page": 1, "section": None}
        ]
        fields["datasets"] = [
            {
                "value": "Example",
                "quote": "We train ResNet-50 on the Example dataset.",
                "page": 1,
                "section": None,
            }
        ]
        fields["limitations"] = [
            {
                "value": "Tested only on images.",
                "quote": "only tested on images.",
                "page": 1,
                "section": None,
            },
            {
                "value": "Invented limitation.",
                "quote": "This is not in the paper.",
                "page": 1,
                "section": None,
            },
        ]
        return LLMResult(PaperExtraction.model_validate(fields), Usage(500, 200))


@pytest.fixture
def eval_dir(tmp_path):
    for folder in ("person", "papers"):
        (tmp_path / folder).mkdir()
    with pymupdf.open() as document:
        document.new_page().insert_text((72, 72), PAGE)
        document.save(tmp_path / "papers" / "paper.pdf")
    return tmp_path


def write_key(eval_dir, finished: bool):
    text = KEY.format(finished="true" if finished else "false")
    (eval_dir / "person" / "paper.toml").write_text(text)


def answers(*replies):
    queue = list(replies)
    return lambda prompt: queue.pop(0)


def test_the_ai_is_not_run_before_the_key_is_finished(eval_dir):
    write_key(eval_dir, finished=False)
    client = FakeClient()
    run(eval_dir, client)
    assert client.paid_calls == 0


def test_a_finished_key_is_run_once(eval_dir):
    write_key(eval_dir, finished=True)
    client = FakeClient()
    run(eval_dir, client)
    run(eval_dir, client)
    assert client.paid_calls == 1


def test_names_match_by_any_alias_and_misses_are_counted(eval_dir):
    write_key(eval_dir, finished=True)
    client = FakeClient()
    run(eval_dir, client)
    replies = answers(
        # part 1: models, datasets, limitations x2
        "c",
        "c",
        "p",
        "w",
        # part 2: "Other set" was missed; the limitation matches AI item 1
        "m",
        "1",
        # part 3: one more miss, then done
        "metrics: accuracy",
        "",
    )
    assert mark(eval_dir, client, replies) == 0

    key = load_key(eval_dir / "person" / "paper.toml")
    marks = load_marks(eval_dir / "person_marks.csv")
    result = person_check.saved_result(eval_dir, "paper", client)
    scores = score_paper(key, result, marks)
    assert scores["models"].key == {"found": 1, "partly": 0, "missed": 0}  # found by alias
    assert scores["datasets"].key == {"found": 1, "partly": 0, "missed": 1}
    assert scores["limitations"].ai == {"correct": 0, "partial": 1, "wrong": 1}
    assert scores["limitations"].key["found"] == 1
    assert scores["metrics"].extra_missed == 1
    assert scores["models"].verified == 1  # quote has 4 words and is on the page


def test_marking_can_stop_and_continue(eval_dir):
    write_key(eval_dir, finished=True)
    client = FakeClient()
    run(eval_dir, client)
    mark(eval_dir, client, answers("c", "q"))
    assert len(load_marks(eval_dir / "person_marks.csv")) == 1
    mark(eval_dir, client, answers("c", "p", "w", "m", "p1", ""))
    marks = load_marks(eval_dir / "person_marks.csv")
    assert ("paper", "extra_done", "", "") in marks


def test_problems_in_a_key(eval_dir):
    (eval_dir / "person" / "paper.toml").write_text(
        'title = ""\nfinished = false\ndatasets = ["PACS", "pacs"]\n'
    )
    found = problems(load_key(eval_dir / "person" / "paper.toml"), eval_dir)
    assert "title is empty" in found
    assert any("listed twice" in p for p in found)


def test_two_spellings_in_one_entry_are_fine_but_todo_notes_are_not(eval_dir):
    write_key(eval_dir, finished=True)
    path = eval_dir / "person" / "paper.toml"
    path.write_text(path.read_text().replace('"Other set"', '"Office-Home | OfficeHome"'))
    assert problems(load_key(path), eval_dir) == []
    path.write_text(path.read_text() + "# TODO: check the PDF\n")
    client = FakeClient()
    run(eval_dir, client)
    assert client.paid_calls == 0
