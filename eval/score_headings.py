"""Measures the heading detector against the checked answer keys in eval/headings/.

    uv run python -m eval.score_headings            # the table
    uv run python -m eval.score_headings --details  # also every wrong and missed heading

A heading counts as found when the detector finds the same text (ignoring its number,
spacing and case) on the same page. Its level is scored separately.
"""

import argparse
import re
import sys
import tomllib
import unicodedata
from pathlib import Path

import pymupdf
from researchgraph_worker.pdf_text import read_layout
from researchgraph_worker.sections import find_sections

from eval.check_gold import find_problems, gold_files, load_gold

EVAL = Path(__file__).parent
NUMBER = re.compile(r"^\s*(?:[0-9]+(?:\.[0-9]+)*|[A-Z](?:\.[0-9]+)*|[IVX]+)\.?\s+")


def key(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    return re.sub(r"[^a-z0-9]", "", NUMBER.sub("", text).casefold())


def score(name: str) -> dict:
    truth = tomllib.loads((EVAL / "headings" / f"{name}.toml").read_text())["heading"]
    with pymupdf.open(EVAL / "papers" / f"{name}.pdf") as document:
        found = find_sections(document)
    wanted = [(h["page"], key(h["text"]), h["level"], h["text"]) for h in truth]
    got = [(s.page, key(s.name), s.level, s.name) for s in found]
    unmatched = list(wanted)
    right, right_level, wrong = 0, 0, []
    for page, k, level, text in got:
        match = next((w for w in unmatched if w[0] == page and w[1] == k), None)
        if match:
            unmatched.remove(match)
            right += 1
            right_level += match[2] == level
        else:
            wrong.append(f"p{page} L{level} {text}")
    missed = [f"p{p} L{lv} {t}" for p, _, lv, t in unmatched]
    return {
        "true": len(wanted),
        "found": len(got),
        "right": right,
        "level": right_level,
        "wrong": wrong,
        "missed": missed,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    names = sorted(p.stem for p in (EVAL / "headings").glob("*.toml"))
    totals = {"true": 0, "found": 0, "right": 0, "level": 0}
    print(
        f"{'paper':<17}{'true':>5}{'found':>6}{'right':>6}{'wrong':>6}{'missed':>7}{'level ok':>9}"
    )
    results = {}
    for name in names:
        r = results[name] = score(name)
        for k in totals:
            totals[k] += r[k]
        print(
            f"{name:<17}{r['true']:>5}{r['found']:>6}{r['right']:>6}{len(r['wrong']):>6}"
            f"{len(r['missed']):>7}{r['level']:>9}"
        )
    precision = totals["right"] / totals["found"] if totals["found"] else 0
    recall = totals["right"] / totals["true"]
    level = totals["level"] / totals["right"] if totals["right"] else 0
    print(f"\nPrecision (found headings that are right): {precision:.0%}")
    print(f"Recall (true headings that were found):    {recall:.0%}")
    print(f"Level right, of the headings found:        {level:.0%}")
    if args.details:
        for name, r in results.items():
            for line in r["wrong"]:
                print(f"  {name}: WRONG  {line}")
            for line in r["missed"]:
                print(f"  {name}: MISSED {line}")

    # The stored text must still hold every gold quote on its page (Phase 3 relies on it).
    problems = 0
    for path in gold_files(EVAL / "gold"):
        pdf = EVAL / "papers" / f"{path.stem}.pdf"
        pages = [p.text for p in read_layout(pdf.read_bytes()).pages]
        found = find_problems(load_gold(path), pages)
        problems += len(found)
        print(f"Gold quotes in {path.stem}: {'all on their pages' if not found else found}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
