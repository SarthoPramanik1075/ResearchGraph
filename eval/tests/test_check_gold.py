import shutil

import pymupdf
import pytest
from researchgraph_schema import FIELD_NAMES

from eval.check_gold import EVAL_DIR, GOLD_FIELDS, GoldPaper, check_file, main

PAGE_1 = "We train a small network on the Example dataset."
PAGE_2 = "Our network reaches the best accuracy so far."

HEADER = """
title = "An invented paper"
source = "made up for this test"
split = "test"
labelled_by = "person"
"""
NOT_STATED = 'not_stated = ["models", "metrics", "future_work"]'
DATASET = f"""
[[datasets]]
value = "Example"
aliases = ["Example dataset"]
page = 1
quote = '''
{PAGE_1}
'''
"""
LIMITATION = f"""
[[limitations]]
value = "It was only tested once."
page = 2
quote = '''{PAGE_2}'''
"""
COMPLETE = HEADER + NOT_STATED + DATASET + LIMITATION


@pytest.fixture
def check(tmp_path):
    """Saves an answer key next to a two-page PDF and returns the problems found."""
    with pymupdf.open() as document:
        for text in (PAGE_1, PAGE_2):
            document.new_page().insert_text((72, 72), text)
        document.save(tmp_path / "paper.pdf")

    def run(toml: str) -> list[str]:
        path = tmp_path / "paper.toml"
        path.write_text(toml, encoding="utf-8")
        return check_file(path, tmp_path)

    return run


def test_complete_file_has_no_problems(check):
    assert check(COMPLETE) == []


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ("small network", "huge network", "datasets #1 (Example): quote not found"),
        (PAGE_2, "best accuracy", "needs at least 4 words"),
        ("page = 2", "page = 1", "the quote is on page 2, not 1"),
        ("page = 2", "page = 0", "limitations #1, page: must be 1 or more"),
        ('value = "Example"', 'value = " "', "datasets #1, value: is empty"),
        ('"models", ', "", "models: add an entry, or list it in not_stated"),
        ('"models"', '"models", "limitations"', "limitations: has entries but is also listed"),
        ('"models"', '"models", "modles"', '"modles" is not a field name'),
        ('split = "test"', 'split = ""', "split: "),
        ("aliases", "alias", "datasets #1, alias: is not expected here"),
        ('value = "Example"', 'value = "Example', "the file cannot be read"),
        (LIMITATION, LIMITATION + DATASET, "'example' is already used in datasets"),
    ],
)
def test_explains_each_mistake(check, old, new, expected):
    assert old in COMPLETE
    problems = check(COMPLETE.replace(old, new, 1))
    assert len(problems) == 1
    assert expected in problems[0]


def test_reports_a_missing_pdf(tmp_path):
    path = tmp_path / "other.toml"
    path.write_text(COMPLETE, encoding="utf-8")
    assert "no PDF called other.pdf" in check_file(path, tmp_path)[0]


def test_must_say_who_wrote_it(check):
    assert check(COMPLETE.replace('labelled_by = "person"', "")) == ["labelled_by: is missing."]


def test_gold_fields_exist_in_both_models():
    assert set(GOLD_FIELDS) <= set(FIELD_NAMES)
    assert set(GOLD_FIELDS) <= set(GoldPaper.model_fields)


def test_blank_template_is_valid_toml_but_not_ready(tmp_path):
    (tmp_path / "gold").mkdir()
    copy = tmp_path / "gold" / "paper.toml"
    shutil.copy(EVAL_DIR / "gold" / "_template.toml", copy)
    problems = check_file(copy, tmp_path)
    # Header: title, source, split, labelled_by. Each block: value, quote, page.
    assert len(problems) == 4 + 3 * len(GOLD_FIELDS)


def test_command_skips_the_template_and_reports_failure(tmp_path, capsys):
    (tmp_path / "gold").mkdir()
    (tmp_path / "gold" / "_template.toml").write_text("", encoding="utf-8")
    assert main([], tmp_path) == 1
    assert "No answer keys yet" in capsys.readouterr().out

    assert main(["missing"], tmp_path) == 1
    assert "no file called missing.toml" in capsys.readouterr().out
