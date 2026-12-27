"""Measures extraction against a person's own short answer key, in both directions:
what the AI got wrong, and what it missed.

Run from the repository root, in this order:

    uv run --env-file .env python -m eval.person_check check    # is my answer key complete?
    uv run --env-file .env python -m eval.person_check run      # extract (only finished keys)
    uv run --env-file .env python -m eval.person_check mark     # judge, stop and resume any time
    uv run --env-file .env python -m eval.person_check score    # the results

Answer keys are in eval/person/ (one per PDF in eval/papers/), marks in eval/person_marks.csv.
The AI is run only for keys marked finished, so nobody sees its answers before writing a key.
"""

import argparse
import csv
import json
import sys
import tomllib
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from researchgraph_schema import FIELD_NAMES, CheckedExtraction, CheckedItem, PaperExtraction
from researchgraph_schema.quotes import check_extraction
from researchgraph_worker.llm import LLMClient, LLMUnavailableError
from researchgraph_worker.pdf_text import read_pdf

from eval.check_gold import EVAL_DIR
from eval.run import cache_path, run_paper
from eval.score import plain

NAME_FIELDS = ("models", "datasets", "metrics")
PROSE_FIELDS = ("limitations", "future_work")
KEY_FIELDS = (*NAME_FIELDS, *PROSE_FIELDS)
COLUMNS = ("paper", "step", "field", "item", "mark", "note")
AI_MARKS = {"c": "correct", "p": "partial", "w": "wrong"}


@dataclass
class PersonKey:
    name: str
    title: str
    source: str
    finished: bool
    entries: dict[str, list[str]] = field(default_factory=dict)
    todo_notes: int = 0


def load_key(path: Path) -> PersonKey:
    text = path.read_text(encoding="utf-8")
    data = tomllib.loads(text)
    return PersonKey(
        todo_notes=text.count("TODO"),
        name=path.stem,
        title=str(data.get("title", "")).strip(),
        source=str(data.get("source", "")).strip(),
        finished=data.get("finished") is True,
        entries={
            f: [str(e).strip() for e in data.get(f, []) if str(e).strip()] for f in KEY_FIELDS
        },
    )


def key_files(eval_dir: Path) -> list[Path]:
    return sorted(p for p in (eval_dir / "person").glob("*.toml") if not p.stem.startswith("_"))


def problems(key: PersonKey, eval_dir: Path) -> list[str]:
    found = []
    if not (eval_dir / "papers" / f"{key.name}.pdf").exists():
        found.append(f"no PDF at eval/papers/{key.name}.pdf")
    if not key.title:
        found.append("title is empty")
    if not any(key.entries.values()):
        found.append("the key has no entries yet")
    if key.todo_notes:
        found.append(f"{key.todo_notes} TODO note(s) left: resolve them, then delete the note")
    for f in KEY_FIELDS:
        seen: set[str] = set()
        for entry in key.entries[f]:
            # Two spellings in one entry ("PAD-CLIP | PADCLIP") are fine; across entries not.
            names = {plain(n): n for n in (names_of(entry) if f in NAME_FIELDS else [entry])}
            for plain_name, name in names.items():
                if plain_name in seen:
                    found.append(f"{f}: '{name}' is listed twice")
            seen |= names.keys()
    return found


def names_of(entry: str) -> list[str]:
    """'CLIP | contrastive language-image pre-training' -> both names."""
    return [n.strip() for n in entry.split("|") if n.strip()]


def auto_match(entry: str, items: Sequence[CheckedItem]) -> CheckedItem | None:
    """The AI item with the same name, ignoring capitals, spaces and hyphens."""
    wanted = {plain(n) for n in names_of(entry)}
    return next((item for item in items if plain(item.value) in wanted), None)


# --- the AI's answers ---------------------------------------------------------------------


def _client() -> LLMClient:
    from researchgraph_worker.llm.gemini_client import GeminiClient

    return GeminiClient()


def saved_result(eval_dir: Path, name: str, client: LLMClient) -> CheckedExtraction | None:
    paper = read_pdf(eval_dir / "papers" / f"{name}.pdf")
    path = cache_path(eval_dir / "cache", name, paper, client)
    if not path.exists():
        return None
    record = json.loads(path.read_text(encoding="utf-8"))
    if record["error"]:
        return None
    return check_extraction(PaperExtraction.model_validate(record["extraction"]), paper.pages)


def run(eval_dir: Path, client: LLMClient) -> int:
    (eval_dir / "cache").mkdir(exist_ok=True)
    for path in key_files(eval_dir):
        key = load_key(path)
        if not key.finished:
            print(f"{key.name}: skipped, the answer key isn't marked finished = true")
            continue
        if found := problems(key, eval_dir):
            print(f"{key.name}: skipped, the answer key has problems: {'; '.join(found)}")
            continue
        paper = read_pdf(eval_dir / "papers" / f"{key.name}.pdf")
        cache = cache_path(eval_dir / "cache", key.name, paper, client)
        if cache.exists():
            print(f"{key.name}: saved result")
            continue
        print(f"{key.name}: extracting...", flush=True)
        try:
            record = run_paper(client, paper)
        except LLMUnavailableError as error:
            # Busy, a limit or the network: nothing was saved, so running again is safe.
            print(f"  not now, try again later: {error}")
            continue
        cache.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
        state = f"FAILED: {record['error']}" if record["error"] else "done"
        print(f"  {state} ({record['input_tokens']:,} tokens in, {record['output_tokens']:,} out)")
    print("Next: uv run --env-file .env python -m eval.person_check mark")
    return 0


# --- marks ----------------------------------------------------------------------------------


def load_marks(path: Path) -> dict[tuple[str, str, str, str], dict[str, str]]:
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as file:
        return {(r["paper"], r["step"], r["field"], r["item"]): r for r in csv.DictReader(file)}


def save_mark(path: Path, row: dict[str, str]) -> None:
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        if new:
            writer.writeheader()
        writer.writerow(row)


class Quit(Exception):
    pass


def _ask(ask: Callable[[str], str], prompt: str, valid: Callable[[str], bool]) -> str:
    while True:
        answer = ask(prompt).strip().lower()
        if answer == "q":
            raise Quit
        if valid(answer):
            return answer
        print("  Please answer as shown, or q to stop for now.")


def mark_paper(
    key: PersonKey,
    result: CheckedExtraction,
    marks_path: Path,
    ask: Callable[[str], str] = input,
) -> None:
    marks = load_marks(marks_path)

    def done(step: str, f: str, item: str) -> bool:
        return (key.name, step, f, item) in marks

    def save(step: str, f: str, item: str, mark: str, note: str = "") -> None:
        row = {"paper": key.name, "step": step, "field": f, "item": item, "mark": mark}
        save_mark(marks_path, row | {"note": note})
        marks[(key.name, step, f, item)] = row

    print(f"\n=== {key.title} ===")
    print("Part 1 of 3: is each AI answer right? c = correct, p = partly, w = wrong")
    for f in FIELD_NAMES:
        for item in getattr(result, f):
            if done("ai", f, item.value):
                continue
            evidence = "quote found" if item.verified else "quote NOT found by our code"
            print(f"\n[{f}] {item.value}\n  page {item.page}, {evidence}: {item.quote!r}")
            answer = _ask(ask, "  c / p / w: ", lambda a: a in AI_MARKS)
            save("ai", f, item.value, AI_MARKS[answer])

    print("\nPart 2 of 3: did the AI find each entry of YOUR list?")
    for f in KEY_FIELDS:
        items = getattr(result, f)
        for entry in key.entries[f]:
            if done("key", f, entry):
                continue
            if f in NAME_FIELDS and (match := auto_match(entry, items)):
                print(f"[{f}] {entry}: found automatically as '{match.value}'")
                save("key", f, entry, "found", match.value)
                continue
            print(f"\n[{f}] your entry: {entry}")
            for number, item in enumerate(items, 1):
                print(f"  {number}. {item.value}")
            print("  Answer the number of the AI item that matches, p and the number if it only")
            print("  partly matches (e.g. p2), or m if the AI missed it.")

            def valid(answer: str, count: int = len(items)) -> bool:
                digits = answer.removeprefix("p")
                return answer == "m" or (digits.isdigit() and 1 <= int(digits) <= count)

            answer = _ask(ask, "  number / pN / m: ", valid)
            if answer == "m":
                save("key", f, entry, "missed")
            else:
                item = items[int(answer.removeprefix("p")) - 1]
                save("key", f, entry, "partly" if answer.startswith("p") else "found", item.value)

    if done("extra_done", "", ""):
        return
    print("\nPart 3 of 3: anything important the AI missed that isn't in your list?")
    print(f"  Write 'field: text', with field one of: {', '.join(FIELD_NAMES)}.")
    print("  Press Enter on an empty line when there is nothing more.")
    while True:
        answer = ask("  > ").strip()
        if answer.lower() == "q":
            raise Quit
        if not answer:
            break
        f, _, text = answer.partition(":")
        if f.strip() not in FIELD_NAMES or not text.strip():
            print(f"  Please write 'field: text', e.g. 'datasets: PACS'. Fields: {FIELD_NAMES}")
            continue
        save("extra", f.strip(), text.strip(), "missed")
    save("extra_done", "", "", "done")


def mark(eval_dir: Path, client: LLMClient, ask: Callable[[str], str] = input) -> int:
    marks_path = eval_dir / "person_marks.csv"
    try:
        for path in key_files(eval_dir):
            key = load_key(path)
            result = saved_result(eval_dir, key.name, client) if key.finished else None
            if result is None:
                print(f"{key.name}: no AI result yet. Finish the key, then run 'run'.")
                continue
            mark_paper(key, result, marks_path, ask)
    except Quit:
        print("\nSaved. Run the same command to continue where you stopped.")
        return 0
    print("\nAll marked. See the results: uv run --env-file .env python -m eval.person_check score")
    return 0


# --- score ----------------------------------------------------------------------------------


@dataclass
class FieldScore:
    ai: dict[str, int] = field(default_factory=lambda: dict.fromkeys(AI_MARKS.values(), 0))
    key: dict[str, int] = field(default_factory=lambda: {"found": 0, "partly": 0, "missed": 0})
    extra_missed: int = 0
    quotes: int = 0
    verified: int = 0


def score_paper(
    key: PersonKey, result: CheckedExtraction, marks: dict[tuple[str, str, str, str], dict]
) -> dict[str, FieldScore]:
    scores = {f: FieldScore() for f in FIELD_NAMES}
    for f in FIELD_NAMES:
        for item in getattr(result, f):
            scores[f].quotes += 1
            scores[f].verified += item.verified
            if row := marks.get((key.name, "ai", f, item.value)):
                scores[f].ai[row["mark"]] += 1
    for f in KEY_FIELDS:
        for entry in key.entries[f]:
            if row := marks.get((key.name, "key", f, entry)):
                scores[f].key[row["mark"]] += 1
    for (paper, step, f, _), _row in marks.items():
        if paper == key.name and step == "extra":
            scores[f].extra_missed += 1
    return scores


def score(eval_dir: Path, client: LLMClient) -> int:
    marks = load_marks(eval_dir / "person_marks.csv")
    totals = {f: FieldScore() for f in FIELD_NAMES}
    for path in key_files(eval_dir):
        key = load_key(path)
        result = saved_result(eval_dir, key.name, client) if key.finished else None
        if result is None:
            print(f"{key.name}: no AI result yet")
            continue
        print(f"\n{key.title}")
        paper_scores = score_paper(key, result, marks)
        print_table(paper_scores)
        for f, s in paper_scores.items():
            t = totals[f]
            for k in s.ai:
                t.ai[k] += s.ai[k]
            for k in s.key:
                t.key[k] += s.key[k]
            t.extra_missed += s.extra_missed
            t.quotes += s.quotes
            t.verified += s.verified
    print("\nAll papers")
    print_table(totals)
    print(
        "\nright = AI answers you marked correct (partly in brackets); found = entries of your"
        " list the AI found (partly in brackets); missed also counts what you added in part 3."
    )
    return 0


def print_table(scores: dict[str, FieldScore]) -> None:
    print(
        f"  {'field':17} {'AI right':>12} {'your list found':>16} {'missed':>7} {'quotes ok':>10}"
    )
    for f, s in scores.items():
        answered = sum(s.ai.values())
        listed = sum(s.key.values())
        right = f"{s.ai['correct']} ({s.ai['partial']}) of {answered}" if answered else "-"
        found = f"{s.key['found']} ({s.key['partly']}) of {listed}" if listed else "-"
        missed = s.key["missed"] + s.extra_missed
        quotes = f"{s.verified} of {s.quotes}" if s.quotes else "-"
        print(f"  {f:17} {right:>12} {found:>16} {missed:>7} {quotes:>10}")


def main(argv: Sequence[str] | None = None, eval_dir: Path = EVAL_DIR) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["check", "run", "mark", "score"])
    args = parser.parse_args(argv)
    if args.command == "check":
        failed = False
        for path in key_files(eval_dir):
            key = load_key(path)
            found = problems(key, eval_dir)
            counts = ", ".join(f"{len(key.entries[f])} {f}" for f in KEY_FIELDS)
            state = "finished" if key.finished else "not finished yet (finished = false)"
            print(f"{key.name}: {counts}; {state}")
            for problem in found:
                print(f"  problem: {problem}")
            failed |= bool(found)
        return 1 if failed else 0
    try:
        client = _client()
    except LLMUnavailableError as error:
        print(error)
        return 1
    return {"run": run, "mark": mark, "score": score}[args.command](eval_dir, client)


if __name__ == "__main__":
    sys.exit(main())
