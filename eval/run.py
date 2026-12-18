"""Runs the extraction on the test papers. Sends a paper to the LLM only with --run.

Run from the repository root:

    uv run --env-file .env python -m eval.run                 # count the tokens
    uv run --env-file .env python -m eval.run resnet --run    # extract one paper
    uv run --env-file .env python -m eval.run resnet --show   # print the saved result
    uv run --env-file .env python -m eval.run --split test    # the final test papers

Results are saved in eval/cache, so the same request is never sent twice.
"""

import argparse
import hashlib
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from researchgraph_schema import FIELD_NAMES, SCHEMA_VERSION, CheckedExtraction, PaperExtraction
from researchgraph_worker.extraction import PROMPT_VERSION, SYSTEM_PROMPT, count_tokens, extract
from researchgraph_worker.llm import LLMClient, LLMError, LLMUnavailableError
from researchgraph_worker.llm.gemini_client import GeminiClient
from researchgraph_worker.pdf_text import PaperText, read_pdf
from researchgraph_worker.quotes import check_extraction

from eval.check_gold import EVAL_DIR, gold_files, load_gold

# US dollars per million tokens (input, output), checked on 2026-12-19.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00),
    # Free tier only. These are wrong if billing is ever turned on for the key.
    "gemini-3.8-flash": (0.00, 0.00),
}


def cost(model: str, input_tokens: int, output_tokens: int) -> float:
    input_price, output_price = PRICES[model]
    return (input_tokens * input_price + output_tokens * output_price) / 1_000_000


def cache_path(cache_dir: Path, name: str, paper: PaperText, client: LLMClient) -> Path:
    """Different for every change that could change the answer."""
    # The full prompt and schema are used, not only their version numbers, so
    # forgetting to increase a version cannot return an old result.
    parts = [paper.file_hash, client.settings, SYSTEM_PROMPT, PaperExtraction.model_json_schema()]
    key = hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()
    return cache_dir / f"{name}-{key[:16]}.json"


def run_paper(client: LLMClient, paper: PaperText) -> dict[str, Any]:
    """Extracts one paper. Answers that cannot be used are recorded, not hidden."""
    record: dict[str, Any] = {
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "prompt_version": PROMPT_VERSION,
        "schema_version": SCHEMA_VERSION,
        **client.settings,
    }
    try:
        result = extract(client, paper.pages)
    except LLMError as error:
        usage = error.usage
        record |= {"error": error.reason, "extraction": None}
    else:
        usage = result.usage
        record |= {"error": None, "extraction": result.data.model_dump()}
    return record | {"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens}


def describe(record: dict[str, Any], paper: PaperText, show: bool) -> list[str]:
    """The result as text. Quotes are checked again each time, which is free."""
    price = cost(record["model"], record["input_tokens"], record["output_tokens"])
    lines = [
        f"  {record['input_tokens']:,} tokens in, {record['output_tokens']:,} out, ${price:.3f}"
    ]
    if record["error"]:
        return [*lines, f"  FAILED: {record['error']}"]

    extraction = PaperExtraction.model_validate(record["extraction"])
    checked: CheckedExtraction = check_extraction(extraction, paper.pages)
    total = verified = 0
    for field in FIELD_NAMES:
        items = getattr(checked, field)
        found = sum(item.verified for item in items)
        total += len(items)
        verified += found
        lines.append(f"  {field}: {found} of {len(items)} quotes verified")
        for item in items:
            if show or not item.verified:
                mark = "ok" if item.verified else f"UNVERIFIED, {item.problem}"
                lines += [f"    - {item.value} [page {item.page}, {mark}]", f"      {item.quote!r}"]
    return [*lines, f"  total: {verified} of {total} quotes verified"]


def main(
    argv: Sequence[str] | None = None, eval_dir: Path = EVAL_DIR, client: LLMClient | None = None
) -> int:
    parser = argparse.ArgumentParser(description="Extract information from the test papers.")
    parser.add_argument("names", nargs="*", help="paper names (default: all in the split)")
    parser.add_argument("--split", choices=["tune", "test"], default="tune")
    parser.add_argument("--run", action="store_true", help="send the papers to the LLM")
    parser.add_argument("--show", action="store_true", help="print every extracted item")
    parser.add_argument("--retry-failed", action="store_true", help="send failed papers again")
    args = parser.parse_args(argv)

    split = {p.stem for p in gold_files(eval_dir / "gold") if load_gold(p).split == args.split}
    if unknown := set(args.names) - split:
        # Stops a test paper from being run by accident while tuning.
        parser.error(f"not in the {args.split} split: {', '.join(sorted(unknown))}")

    try:
        client = client or GeminiClient()
    except LLMUnavailableError as error:
        print(error)
        return 1
    model, max_tokens = client.settings["model"], client.settings["max_tokens"]
    cache_dir = eval_dir / "cache"
    cache_dir.mkdir(exist_ok=True)
    failed = False
    new_input, new_papers = 0, 0

    for name in args.names or sorted(split):
        paper = read_pdf(eval_dir / "papers" / f"{name}.pdf")
        path = cache_path(cache_dir, name, paper, client)
        record = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
        if record and record["error"] and args.retry_failed:
            record = None

        if record:
            print(f"{name}: saved result")
        elif args.run:
            print(f"{name}: extracting...", flush=True)
            try:
                record = run_paper(client, paper)
            except LLMUnavailableError as error:
                # A connection or account problem says nothing about the paper, so
                # it is not saved and the next run tries again.
                print(f"  API ERROR, nothing saved: {error}")
                failed = True
                continue
            path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
        else:
            try:
                tokens = count_tokens(client, paper.pages)
            except LLMUnavailableError as error:
                print(f"{name}: API ERROR, no estimate: {error}")
                failed = True
                continue
            new_input += tokens
            new_papers += 1
            highest = cost(model, tokens, max_tokens)
            print(f"{name}: {tokens:,} tokens in, at most ${highest:.2f}")
            continue

        failed |= record["error"] is not None
        print("\n".join(describe(record, paper, args.show)))

    if new_papers:
        fixed = cost(model, new_input, 0)
        highest = cost(model, new_input, new_papers * max_tokens)
        print(f"\nNothing was run. {new_papers} new: ${fixed:.2f} for input, at most")
        print(f"${highest:.2f} if every answer reaches the {max_tokens:,} token limit.")
        print("Add --run to extract.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
