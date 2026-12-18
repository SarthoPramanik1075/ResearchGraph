import csv
import json

import pymupdf
import pytest
from researchgraph_schema import FIELD_NAMES, ExtractedItem

from eval import mark, score
from eval.check_gold import GoldItem, GoldName
from eval.score import ScoreError, score_matches, score_names

SENTENCE = "We train a small network on the Example dataset."


def item(value):
    return ExtractedItem(value=value, quote=SENTENCE, page=1, section=None)


def key(value, *aliases, optional=False):
    return GoldName(value=value, aliases=list(aliases), quote="q", page=1, optional=optional)


def test_names_match_by_alias_and_spelling():
    result = score_names(
        [item("top 1 Error"), item("COCO"), item("Invented")],
        [key("top-1 error"), key("MS COCO", "COCO"), key("CIFAR-10")],
    )
    assert (result.found, result.required, result.accepted) == (2, 3, 2)
    assert result.extra == ["Invented"]
    assert result.missed == ["CIFAR-10"]


def test_different_versions_are_not_the_same_name():
    result = score_names([item("ResNet-101")], [key("ResNet-10")])
    assert (result.found, result.extra) == (0, ["ResNet-101"])


def test_optional_names_are_accepted_but_never_missed():
    names = [key("VGG", optional=True), key("R-CNN", optional=True)]
    result = score_names([item("VGG")], names)
    assert (result.found, result.required, result.accepted) == (0, 0, 1)
    assert result.extra == result.missed == []


def test_a_second_name_for_the_same_entry_is_not_counted_twice():
    result = score_names([item("AP"), item("average precision")], [key("AP", "average precision")])
    assert (result.found, result.accepted, result.repeated) == (1, 1, 1)


def test_one_statement_can_match_several_key_entries():
    entries = [GoldItem(value=value, quote="q", page=1) for value in ("a", "b", "c")]
    result = score_matches([item("both"), item("new")], entries, {"both": ["a", "b"], "new": []})
    assert (result.found, result.extra, result.missed) == (2, ["new"], ["c"])


def test_incomplete_or_wrong_matches_are_errors():
    entries = [GoldItem(value="a", quote="q", page=1)]
    with pytest.raises(ScoreError, match="no row"):
        score_matches([item("new")], entries, {})
    with pytest.raises(ScoreError, match="unknown key entry"):
        score_matches([item("new")], entries, {"new": ["typo"]})


@pytest.fixture
def eval_dir(tmp_path):
    for folder in ("gold", "papers", "results"):
        (tmp_path / folder).mkdir()
    (tmp_path / "gold" / "paper.toml").write_text(
        'title = "Invented"\nsource = "test"\nsplit = "test"\nlabelled_by = "person"\n'
        f'[[datasets]]\nvalue = "Example"\npage = 1\nquote = "{SENTENCE}"\n'
        f'[[limitations]]\nvalue = "Small."\npage = 1\nquote = "{SENTENCE}"\n'
    )
    with pymupdf.open() as document:
        document.new_page().insert_text((72, 72), SENTENCE)
        document.save(tmp_path / "papers" / "paper.pdf")
    fields = {name: [] for name in FIELD_NAMES}
    fields["datasets"] = [item("Example").model_dump()]
    fields["findings"] = [item("It works.").model_dump(), item("It is fast.").model_dump()]
    fields["limitations"] = [item("The network is small.").model_dump()]
    record = {"error": None, "extraction": fields, "input_tokens": 5, "output_tokens": 6}
    (tmp_path / "results" / "paper.json").write_text(json.dumps(record))
    (tmp_path / "matches.csv").write_text(
        "paper,field,value,key,judged_by\npaper,limitations,The network is small.,Small.,person\n"
    )
    return tmp_path


def test_report(eval_dir, capsys):
    assert score.main(eval_dir) == 0
    output = capsys.readouterr().out
    assert "all: quotes verified 4 of 4 (100%)" in output
    assert "names: in the key 1 of 1 (100%), found 1 of 1 (100%)" in output


def test_a_missing_result_gives_no_score(eval_dir, capsys):
    (eval_dir / "results" / "paper.json").unlink()
    assert score.main(eval_dir) == 1
    assert "no final result for paper" in capsys.readouterr().out


def test_marking_can_be_stopped_and_continued(eval_dir, capsys):
    def answers(*given):
        given = iter(given)
        return lambda _: next(given)

    assert mark.main(eval_dir, answers("x", "c", "q")) == 0
    assert "1 left" in capsys.readouterr().out
    # Only the second finding is asked now. The limitation is in the key, so it is never asked.
    assert mark.main(eval_dir, answers("w")) == 0
    with (eval_dir / "marks.csv").open() as file:
        marks = [(row["value"], row["mark"]) for row in csv.DictReader(file)]
    assert marks == [("It works.", "correct"), ("It is fast.", "wrong")]
    score.main(eval_dir)
    assert "findings: 1 correct, 0 partial, 1 wrong" in capsys.readouterr().out
