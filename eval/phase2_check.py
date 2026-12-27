"""Phase 2 check: reads every eval paper with the worker's own reader and reports, per paper,
how long reading took, what would be stored, and how many sections were found.

    uv run python -m eval.phase2_check

No internet and no database needed: the time measured is the worker's own work. Downloads
and database writes come on top and depend on the network.
"""

import json
import resource
import sys
import time
import tomllib
from pathlib import Path

from researchgraph_worker.pdf_text import read_layout

EVAL = Path(__file__).parent


def stored_kb(layout) -> float:
    """About what paper_texts holds for this paper (as JSON text)."""
    pages = [{"text": p.text, "width": p.width, "height": p.height} for p in layout.pages]
    lines = [[ln.page, ln.x0, ln.y0, ln.x1, ln.y1, ln.start, ln.end] for ln in layout.lines]
    sections = [
        {"name": s.name, "level": s.level, "page": s.page, "y": s.y} for s in layout.sections
    ]
    return len(json.dumps([pages, lines, sections])) / 1024


def main() -> int:
    papers = sorted((EVAL / "papers").glob("*.pdf"))
    if not papers:
        print("No PDFs in eval/papers/. See eval/headings/README.md to download them.")
        return 1
    header = ("paper", "MB", "pages", "read s", "stored KB", "sections", "key")
    print("{:17} {:>5} {:>5} {:>6} {:>9} {:>8} {:>4}".format(*header))
    total_s = 0.0
    for path in papers:
        data = path.read_bytes()
        started = time.perf_counter()
        layout = read_layout(data)
        seconds = time.perf_counter() - started
        total_s += seconds
        key_file = EVAL / "headings" / f"{path.stem}.toml"
        key = len(tomllib.loads(key_file.read_text())["heading"]) if key_file.exists() else "-"
        print(
            f"{path.stem:17} {len(data) / 2**20:5.1f} {len(layout.pages):5} {seconds:6.2f}"
            f" {stored_kb(layout):9.0f} {len(layout.sections):8} {key:>4}"
        )
    # ru_maxrss is in bytes on macOS and in kilobytes on Linux.
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_mb = peak / 2**20 if sys.platform == "darwin" else peak / 1024
    print(f"\nAll {len(papers)} papers read in {total_s:.1f} s; most memory used: {peak_mb:.0f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
