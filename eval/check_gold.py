"""Checks the answer keys: is each file complete, and is every quote in its PDF?

Run from the repository root:

    uv run python -m eval.check_gold            # all papers
    uv run python -m eval.check_gold resnet     # one paper
"""

import argparse
import sys
import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from researchgraph_schema import QuoteProblem
from researchgraph_worker.pdf_text import PdfError, read_pdf
from researchgraph_worker.quotes import MIN_QUOTE_WORDS, check_quote

EVAL_DIR = Path(__file__).parent

# The other three fields (problem, method, findings) have no answer key. A person
# marks the LLM's answers for them afterwards.
GOLD_FIELDS = ("models", "datasets", "metrics", "limitations", "future_work")

FilledText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class GoldItem(BaseModel):
    """One correct answer."""

    model_config = ConfigDict(extra="forbid")

    value: FilledText
    quote: FilledText
    page: int = Field(ge=1)
    # Accepted if the LLM gives it, but not counted as missed if it does not.
    optional: bool = False


class GoldName(GoldItem):
    """A model, dataset or metric. The LLM may use any of its names."""

    aliases: list[FilledText] = []


class GoldPaper(BaseModel):
    """The answer key for one paper."""

    model_config = ConfigDict(extra="forbid")

    title: FilledText
    source: FilledText
    split: Literal["tune", "test"]
    # A key written by an AI does not show accuracy, so the report must say who wrote it.
    labelled_by: Literal["person", "claude"]
    # Listing a field here shows that it was left empty on purpose.
    not_stated: list[str] = []

    models: list[GoldName] = []
    datasets: list[GoldName] = []
    metrics: list[GoldName] = []
    limitations: list[GoldItem] = []
    future_work: list[GoldItem] = []


def load_gold(path: Path) -> GoldPaper:
    return GoldPaper.model_validate(tomllib.loads(path.read_text(encoding="utf-8")))


def gold_files(gold_dir: Path) -> list[Path]:
    """All answer keys. Files starting with "_" are templates."""
    return sorted(path for path in gold_dir.glob("*.toml") if not path.name.startswith("_"))


def find_problems(gold: GoldPaper, pages: Sequence[str]) -> list[str]:
    problems = [
        f'not_stated: "{name}" is not a field name.'
        for name in gold.not_stated
        if name not in GOLD_FIELDS
    ]
    for field in GOLD_FIELDS:
        items = getattr(gold, field)
        if not items and field not in gold.not_stated:
            problems.append(f"{field}: add an entry, or list it in not_stated.")
        if items and field in gold.not_stated:
            problems.append(f"{field}: has entries but is also listed in not_stated.")

        used_names: set[str] = set()
        for number, item in enumerate(items, 1):
            where = f"{field} #{number} ({item.value[:40]})"
            names = {name.casefold() for name in (item.value, *getattr(item, "aliases", []))}
            if repeated := names & used_names:
                problems.append(f"{where}: {min(repeated)!r} is already used in {field}.")
            used_names |= names

            result = check_quote(item.quote, item.page, pages)
            if result.problem is QuoteProblem.TOO_SHORT:
                problems.append(f"{where}: the quote needs at least {MIN_QUOTE_WORDS} words.")
            elif result.problem is QuoteProblem.NOT_FOUND:
                problems.append(
                    f"{where}: quote not found in the PDF. Copy it again, or choose a sentence "
                    "without formulas, tables or footnotes in it."
                )
            elif result.page != item.page:
                problems.append(f"{where}: the quote is on page {result.page}, not {item.page}.")
    return problems


def _explain(error: ValidationError) -> list[str]:
    """Turns Pydantic errors into "models #2, page: ..." with entries counted from 1."""
    messages = []
    for detail in error.errors():
        place = ""
        for part in detail["loc"]:
            place += f" #{part + 1}" if isinstance(part, int) else f", {part}" if place else part
        messages.append(f"{place}: {_PLAIN_MESSAGES.get(detail['type'], detail['msg'])}")
    return messages


_PLAIN_MESSAGES = {
    "string_too_short": "is empty. Fill it in, or delete the block if you don't need it.",
    "greater_than_equal": "must be 1 or more. The first page of the PDF is 1.",
    "missing": "is missing.",
    "extra_forbidden": "is not expected here. Check the spelling and which block it is in.",
}


def check_file(gold_path: Path, papers_dir: Path) -> list[str]:
    """Returns everything wrong with one answer key. An empty list means it is ready."""
    try:
        gold = load_gold(gold_path)
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        return [f"the file cannot be read: {error}"]
    except ValidationError as error:
        return _explain(error)

    pdf_path = papers_dir / f"{gold_path.stem}.pdf"
    try:
        pages = read_pdf(pdf_path).pages
    except FileNotFoundError:
        return [f"there is no PDF called {pdf_path.name} in {papers_dir}."]
    except PdfError as error:
        return [f"{pdf_path.name}: {error}"]
    return find_problems(gold, pages)


def main(argv: Sequence[str] | None = None, eval_dir: Path = EVAL_DIR) -> int:
    parser = argparse.ArgumentParser(description="Check the answer keys in eval/gold.")
    parser.add_argument("names", nargs="*", help="paper names, e.g. resnet (default: all)")
    names = parser.parse_args(argv).names

    gold_dir = eval_dir / "gold"
    paths = [gold_dir / f"{name}.toml" for name in names] or gold_files(gold_dir)
    if not paths:
        print("No answer keys yet. Copy eval/gold/_template.toml to start one.")
        return 1

    ready = 0
    for path in paths:
        if not path.is_file():
            problems = [f"there is no file called {path.name} in {gold_dir}."]
        else:
            problems = check_file(path, eval_dir / "papers")
        ready += not problems
        print(f"{path.stem}: {'ready' if not problems else f'{len(problems)} to fix'}")
        for problem in problems:
            print(f"  - {problem}")

    print(f"\n{ready} of {len(paths)} ready.")
    return 0 if ready == len(paths) else 1


if __name__ == "__main__":
    sys.exit(main())
