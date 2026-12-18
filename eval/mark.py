"""Asks a person to judge the answers that code cannot score.

Run from the repository root. You can stop at any time and continue later:

    uv run python -m eval.mark

Only the test papers are included. It asks about the research problem, method and
findings, and about limitations and future work that are not in the answer key.
"""

import csv
import sys
from collections.abc import Callable
from pathlib import Path

from eval.check_gold import EVAL_DIR
from eval.score import (
    MATCHED_FIELDS,
    ScoreError,
    load_matches,
    load_results,
    read_rows,
)

COLUMNS = ("paper", "field", "value", "mark")
ANSWERS = {"c": "correct", "p": "partial", "w": "wrong"}


def questions(eval_dir: Path) -> list[dict[str, str]]:
    rows = []
    for result in load_results(eval_dir):
        if result.gold.split != "test":
            continue
        for field in ("research_problem", "method", "findings", *MATCHED_FIELDS):
            matches = load_matches(eval_dir, result.name, field)
            for item in getattr(result.checked, field):
                if not matches.get(item.value):
                    rows.append(
                        {
                            "paper": result.name,
                            "field": field,
                            "value": item.value,
                            "quote": item.quote,
                            "page": str(item.page),
                            "found": "yes" if item.verified else "NO, our code did not find it",
                        }
                    )
    return rows


def save(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, COLUMNS, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main(eval_dir: Path = EVAL_DIR, ask: Callable[[str], str] = input) -> int:
    path = eval_dir / "marks.csv"
    try:
        rows = questions(eval_dir)
    except (ScoreError, FileNotFoundError) as error:
        print(f"Cannot start: {error}")
        return 1
    done = {(row["paper"], row["field"], row["value"]): row["mark"] for row in read_rows(path)}
    for row in rows:
        row["mark"] = done.get((row["paper"], row["field"], row["value"]), "")

    print("Is the statement right, according to the paper? Open the PDF at the page shown.")
    print("c = correct, p = partly correct, w = wrong or not in the paper, q = stop and save")
    for number, row in enumerate(rows, 1):
        if row["mark"]:
            continue
        print(f"\n[{number} of {len(rows)}] eval/papers/{row['paper']}.pdf, page {row['page']}")
        print(f"{row['field'].replace('_', ' ').upper()}: {row['value']}")
        print(f"Quote: {row['quote']!r}\nQuote found in the PDF: {row['found']}")
        answer = ""
        while answer not in (*ANSWERS, "q"):
            try:
                answer = ask("c / p / w / q: ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                answer = "q"
        if answer == "q":
            break
        row["mark"] = ANSWERS[answer]
        save(path, rows)  # after every answer, so nothing is lost

    left = sum(not row["mark"] for row in rows)
    print(f"\nSaved. {left} left." if left else "\nAll done, thank you!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
