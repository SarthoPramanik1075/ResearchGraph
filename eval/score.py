"""Scores the final extraction results against the answer keys. Uses no LLM.

Run from the repository root:

    uv run python -m eval.score

Three kinds of checks, because they answer different questions:

- Quotes: our code searches each one in the PDF.
- Names (models, datasets, metrics): compared with the answer key by code.
- Limitations and future work: matches.csv says which key entry each one matches.
  Someone decided that by reading, and the file says who.
"""

import csv
import json
import re
import sys
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from researchgraph_schema import FIELD_NAMES, CheckedExtraction, ExtractedItem, PaperExtraction
from researchgraph_worker.pdf_text import read_pdf
from researchgraph_worker.quotes import check_extraction

from eval.check_gold import EVAL_DIR, GoldItem, GoldName, GoldPaper, gold_files, load_gold

NAME_FIELDS = ("models", "datasets", "metrics")
MATCHED_FIELDS = ("limitations", "future_work")
MARKS = ("correct", "partial", "wrong")


class ScoreError(Exception):
    """The files do not fit together, so a score would be misleading."""


@dataclass
class Score:
    """Compares one or more fields with the answer key."""

    found: int = 0  # required key entries that the LLM gave
    required: int = 0
    accepted: int = 0  # different key entries that the LLM gave, including optional ones
    extra: list[str] = field(default_factory=list)  # not in the key
    missed: list[str] = field(default_factory=list)
    repeated: int = 0  # second names for an entry that was already given

    def __add__(self, other: "Score") -> "Score":
        return Score(
            self.found + other.found,
            self.required + other.required,
            self.accepted + other.accepted,
            self.extra + other.extra,
            self.missed + other.missed,
            self.repeated + other.repeated,
        )


@dataclass
class PaperResult:
    name: str
    gold: GoldPaper
    checked: CheckedExtraction
    input_tokens: int
    output_tokens: int


def plain(name: str) -> str:
    """Ignores capitals, spaces and hyphens, so "Top-1 Error" equals "top 1 error"."""
    return re.sub(r"[\s\-\u2010-\u2015_]+", "", unicodedata.normalize("NFKC", name).casefold())


def score_names(items: Sequence[ExtractedItem], key: Sequence[GoldName]) -> Score:
    entries = {plain(name): i for i, entry in enumerate(key) for name in _all_names(entry)}
    given = [entries.get(plain(item.value)) for item in items]
    extra = [item.value for item, entry in zip(items, given, strict=True) if entry is None]
    return _compare(key, [entry for entry in given if entry is not None], extra)


def _all_names(entry: GoldName) -> list[str]:
    return [entry.value, *entry.aliases]


def score_matches(
    items: Sequence[ExtractedItem], key: Sequence[GoldItem], matches: dict[str, list[str]]
) -> Score:
    """``matches`` gives the key entries for each LLM value. An empty list means none."""
    positions = {entry.value: i for i, entry in enumerate(key)}
    given, extra = [], []
    for item in items:
        if item.value not in matches:
            raise ScoreError(f"matches.csv has no row for: {item.value}")
        for value in matches[item.value]:
            if value not in positions:
                raise ScoreError(f"matches.csv names an unknown key entry: {value}")
            given.append(positions[value])
        if not matches[item.value]:
            extra.append(item.value)
    return _compare(key, given, extra)


def _compare(key: Sequence[GoldItem], given: list[int], extra: list[str]) -> Score:
    entries = set(given)
    required = {i for i, entry in enumerate(key) if not entry.optional}
    return Score(
        found=len(entries & required),
        required=len(required),
        accepted=len(entries),
        extra=extra,
        missed=[key[i].value for i in sorted(required - entries)],
        repeated=len(given) - len(entries),
    )


def read_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def load_matches(eval_dir: Path, paper: str, field_name: str) -> dict[str, list[str]]:
    matches: dict[str, list[str]] = {}
    for row in read_rows(eval_dir / "matches.csv"):
        if (row["paper"], row["field"]) == (paper, field_name):
            matches.setdefault(row["value"], []).extend([row["key"]] if row["key"] else [])
    return matches


def load_results(eval_dir: Path) -> list[PaperResult]:
    """The final result of every paper. Every paper with an answer key must have one."""
    results = []
    for gold_path in gold_files(eval_dir / "gold"):
        name = gold_path.stem
        path = eval_dir / "results" / f"{name}.json"
        if not path.exists():
            raise ScoreError(f"there is no final result for {name}")
        record = json.loads(path.read_text(encoding="utf-8"))
        if record["error"]:
            raise ScoreError(f"the extraction of {name} failed: {record['error']}")
        pages = read_pdf(eval_dir / "papers" / f"{name}.pdf").pages
        results.append(
            PaperResult(
                name=name,
                gold=load_gold(gold_path),
                checked=check_extraction(
                    PaperExtraction.model_validate(record["extraction"]), pages
                ),
                input_tokens=record["input_tokens"],
                output_tokens=record["output_tokens"],
            )
        )
    return results


def score_field(eval_dir: Path, result: PaperResult, name: str) -> Score:
    items, key = getattr(result.checked, name), getattr(result.gold, name)
    if name in NAME_FIELDS:
        return score_names(items, key)
    return score_matches(items, key, load_matches(eval_dir, result.name, name))


def share(part: int, whole: int) -> str:
    return f"{part} of {whole} ({part / whole:.0%})" if whole else "none"


def total(scores: Iterable[Score]) -> Score:
    return sum(scores, Score())


def describe_quotes(results: Sequence[PaperResult]) -> str:
    items = [
        item for result in results for name in FIELD_NAMES for item in getattr(result.checked, name)
    ]
    return share(sum(item.verified for item in items), len(items))


def describe(score: Score) -> str:
    precision = share(score.accepted, score.accepted + len(score.extra))
    return f"in the key {precision}, found {share(score.found, score.required)}"


def main(eval_dir: Path = EVAL_DIR) -> int:
    try:
        results = load_results(eval_dir)
        scores = {
            (result.name, name): score_field(eval_dir, result, name)
            for result in results
            for name in NAME_FIELDS + MATCHED_FIELDS
        }
    except (ScoreError, FileNotFoundError) as error:
        print(f"No score: {error}")
        return 1

    for split in ("test", "tune"):
        group = [result for result in results if result.gold.split == split]
        print(f"\n===== {split} papers =====")
        for result in group:
            names = total(scores[result.name, name] for name in NAME_FIELDS)
            print(f"{result.name} ({result.input_tokens:,} in, {result.output_tokens:,} out)")
            print(f"  quotes verified {describe_quotes([result])}")
            print(f"  names: {describe(names)}")
        print(f"all: quotes verified {describe_quotes(group)}")
        for name in FIELD_NAMES:
            items = [item for result in group for item in getattr(result.checked, name)]
            print(f"{name}: quotes verified {share(sum(i.verified for i in items), len(items))}")
            if name in NAME_FIELDS + MATCHED_FIELDS:
                score = total(scores[result.name, name] for result in group)
                print(f"  {describe(score)}, {score.repeated} repeated")
                print(f"  not in the key: {score.extra}\n  missed: {score.missed}")
        print(f"names: {describe(total(scores[r.name, n] for r in group for n in NAME_FIELDS))}")

    print("\n===== marked by a person =====")
    marks = [row for row in read_rows(eval_dir / "marks.csv") if row["mark"]]
    if not marks:
        print("Nothing yet. Run: uv run python -m eval.mark")
    for name in dict.fromkeys(row["field"] for row in marks):
        given = [row["mark"] for row in marks if row["field"] == name]
        print(f"{name}: " + ", ".join(f"{given.count(mark)} {mark}" for mark in MARKS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
