"""Checks the heading answer keys: every heading's text is on the page it names.

    uv run python -m eval.check_headings
"""

import re
import sys
import tomllib
import unicodedata
from pathlib import Path

from researchgraph_worker.pdf_text import read_pdf

EVAL = Path(__file__).parent


def letters(text: str) -> str:
    """Only letters and digits, lower case: ignores spacing, line breaks, ligatures."""
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKC", text).casefold())


def main() -> int:
    problems = 0
    for key in sorted((EVAL / "headings").glob("*.toml")):
        data = tomllib.loads(key.read_text())
        pdf = EVAL / "papers" / f"{key.stem}.pdf"
        if not pdf.exists():
            print(f"{key.stem}: PDF missing ({pdf})")
            problems += 1
            continue
        pages = read_pdf(pdf).pages
        headings = data.get("heading", [])
        for h in headings:
            page, level, text = h["page"], h["level"], h["text"]
            if level not in (1, 2) or not 1 <= page <= len(pages):
                print(f"{key.stem}: bad page or level: {h}")
                problems += 1
            elif letters(text) not in letters(pages[page - 1]):
                print(f"{key.stem}: not on page {page}: {text!r}")
                problems += 1
        status = f"checked by {data['checked_by']}" if data.get("checked_by") else "NOT CHECKED YET"
        print(f"{key.stem}: {len(headings)} headings, {status}")
    print("All headings found on their pages." if not problems else f"{problems} problem(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
