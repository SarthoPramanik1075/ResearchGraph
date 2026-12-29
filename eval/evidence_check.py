"""Phase 3, Task 4: how much of the AI's evidence our code can confirm, on papers the prompt
was never tuned on.

Each item gets the badge the website will show, decided by the worker's own rules
(researchgraph_worker.extracting.item_row): verified, found_in_table or unverified.

Run from the repository root:

    uv run --env-file .env python -m eval.evidence_check run      # extract what isn't saved yet
    uv run --env-file .env python -m eval.evidence_check report   # the numbers
    uv run --env-file .env python -m eval.evidence_check report --show   # and each unverified item

Results are saved in eval/cache (shared with eval.person_check), so nothing is sent twice.
The free AI tier allows about 20 requests a day, so `run` stops at the first "limit reached".
"""

import argparse
import json
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from researchgraph_schema import FIELD_NAMES, PaperExtraction
from researchgraph_schema.quotes import check_extraction
from researchgraph_worker.extracting import item_row
from researchgraph_worker.llm import LLMClient, LLMUnavailableError
from researchgraph_worker.pdf_text import read_pdf

from eval.check_gold import EVAL_DIR
from eval.run import cache_path, run_paper

# Never used to tune the prompt: the person's 2 papers, and 3 chosen on 2026-12-28.
PAPERS = ("admat", "clip-dg-survey", "lora", "vit", "distilbert")
BADGES = ("verified", "found_in_table", "unverified")


def _client() -> LLMClient:
    from researchgraph_worker.llm.gemini_client import GeminiClient

    return GeminiClient()


def run(eval_dir: Path, client: LLMClient, papers: Sequence[str] = PAPERS) -> int:
    (eval_dir / "cache").mkdir(exist_ok=True)
    for name in papers:
        paper = read_pdf(eval_dir / "papers" / f"{name}.pdf")
        cache = cache_path(eval_dir / "cache", name, paper, client)
        if cache.exists():
            print(f"{name}: saved result")
            continue
        print(f"{name}: extracting...", flush=True)
        try:
            record = run_paper(client, paper)
        except LLMUnavailableError as error:
            print(f"  not now: {str(error)[:160]}")
            if error.limit_reached:
                print("The daily limit is used up. Run again after midnight Pacific time.")
                return 1
            # A busy service is busy for every paper, and each attempt can count towards
            # the daily limit, so stop instead of trying the rest.
            print("The AI service is busy. Try again later.")
            return 1
        cache.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
        state = f"FAILED: {record['error']}" if record["error"] else "done"
        print(f"  {state} ({record['input_tokens']:,} tokens in, {record['output_tokens']:,} out)")
    return 0


def badges(answer: PaperExtraction, pages: Sequence[str]) -> list[tuple[str, dict]]:
    """(field, stored row) for every item, as the worker would store it."""
    checked = check_extraction(answer, pages)
    rows = []
    for field in FIELD_NAMES:
        for item in getattr(checked, field):
            row = item_row(field, item, list(pages))
            if row is not None:
                rows.append((field, row))
    return rows


WIDTHS = (10, 8, 12)


def _line(label: str, counts: Counter, width: int) -> str:
    total = sum(counts[b] for b in BADGES)
    shares = "".join(
        f"{f'{100 * counts[b] / total:.0f}%' if total else '-':>{w}}"
        for b, w in zip(BADGES, WIDTHS, strict=True)
    )
    return f"{label:<{width}}{total:>6}{shares}"


def report(
    eval_dir: Path, client: LLMClient, papers: Sequence[str] = PAPERS, show: bool = False
) -> int:
    per_field: dict[str, Counter] = {field: Counter() for field in FIELD_NAMES}
    missing = []
    header = f"{'items':>6}{'verified':>10}{'table':>8}{'unverified':>12}"
    print(f"{'paper':<16}{header}{'tokens in':>11}{'out':>8}")
    for name in papers:
        paper = read_pdf(eval_dir / "papers" / f"{name}.pdf")
        cache = cache_path(eval_dir / "cache", name, paper, client)
        if not cache.exists():
            missing.append(name)
            continue
        record = json.loads(cache.read_text(encoding="utf-8"))
        if record["error"]:
            print(f"{name:<16}FAILED: {record['error']}")
            continue
        rows = badges(PaperExtraction.model_validate(record["extraction"]), paper.pages)
        for field, row in rows:
            per_field[field][row["evidence"]] += 1
        counts = Counter(row["evidence"] for _, row in rows)
        print(
            _line(name, counts, 16) + f"{record['input_tokens']:>11,}{record['output_tokens']:>8,}"
        )
        if show:
            for field, row in rows:
                if row["evidence"] == "unverified":
                    quote = (row["quote"] or "")[:90]
                    print(f"    {field}: {row['value'][:60]!r} p.{row['page']} | {quote!r}")

    print(f"\n{'field':<18}{header}")
    for field, counts in per_field.items():
        print(_line(field, counts, 18))
    print(_line("all", sum(per_field.values(), Counter()), 18))
    if missing:
        print(f"\nNot extracted yet: {', '.join(missing)}. Run: python -m eval.evidence_check run")
    return 0


def main(argv: Sequence[str] | None = None, eval_dir: Path = EVAL_DIR) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("run", "report"))
    parser.add_argument("--show", action="store_true", help="list each unverified item")
    args = parser.parse_args(argv)
    client = _client()
    if args.command == "run":
        return run(eval_dir, client)
    return report(eval_dir, client, show=args.show)


if __name__ == "__main__":
    sys.exit(main())
