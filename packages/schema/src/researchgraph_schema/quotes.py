"""Checks that the quotes returned by the LLM really are in the PDF. Shared by the worker
(after extraction) and the API (when a user edits a quote).

The rule: a quote is verified only if its words appear in the PDF in the same
order with nothing added, removed or changed. We ignore differences that come
from page layout (spacing, hyphens, ligatures, curly quotes), because the
same sentence can look different once it is extracted from a PDF.
"""

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache

from researchgraph_schema.extraction import (
    FIELD_NAMES,
    CheckedExtraction,
    CheckedItem,
    ExtractedItem,
    PaperExtraction,
    QuoteProblem,
)

# A very short quote such as "the model" is in every paper, so finding it would
# prove nothing.
MIN_QUOTE_WORDS = 4

_SAME_CHARACTER = str.maketrans(
    {
        **dict.fromkeys("\u2018\u2019\u201a\u201b", "'"),
        **dict.fromkeys("\u201c\u201d\u201e\u201f", '"'),
        **dict.fromkeys("\u2010\u2011\u2012\u2013\u2014\u2015\u2212", "-"),
        # Invisible characters: soft hyphen, zero-width spaces, byte order mark.
        **dict.fromkeys("\u00ad\u200b\u200c\u200d\u2060\ufeff"),
    }
)
_HYPHEN_IN_WORD = re.compile(r"(?<=[^\W\d_])-\s*(?=[^\W\d_])")


@dataclass(frozen=True)
class QuoteCheck:
    # The page the quote starts on, or None if it was not verified.
    page: int | None
    problem: QuoteProblem | None = None

    @property
    def verified(self) -> bool:
        return self.page is not None


# Cached because every quote in a paper is checked against the same pages.
@lru_cache(maxsize=1024)
def normalize(text: str) -> str:
    """Removes differences that only come from page layout."""
    # NFKC turns ligatures such as "ﬁ" into normal letters ("fi").
    text = unicodedata.normalize("NFKC", text.translate(_SAME_CHARACTER))
    # "trans-" + "former" on two lines is one word, but "state-of-" + "the-art"
    # keeps its hyphen. The PDF does not tell us which is which, so we ignore
    # hyphens between letters on both sides. Hyphens next to digits stay,
    # because "1-2" and "12" mean different things.
    text = _HYPHEN_IN_WORD.sub("", text)
    return " ".join(text.split())


def _find_pattern(quote: str) -> re.Pattern[str]:
    """Builds a search for a normalized quote that ignores spacing.

    PDF text often has missing or extra spaces, as in "[2,19]" or "d model".
    Between two digits a space does matter: "1 2" is not "12".
    """
    words = quote.split()
    pattern = " ?".join(re.escape(char) for char in words[0])
    for previous, word in zip(words, words[1:], strict=False):
        between_digits = previous[-1].isdigit() and word[0].isdigit()
        pattern += " " if between_digits else " ?"
        pattern += " ?".join(re.escape(char) for char in word)
    # Inside a number, do not allow any space.
    pattern = re.sub(r"(?<=\d) \?(?=\d)", "", pattern)

    # Only match whole words: "trained on Image" is not in "trained on ImageNet".
    start = r"(?<!\w)" if quote[0].isalnum() else ""
    end = r"(?!\w)" if quote[-1].isalnum() else ""
    return re.compile(start + pattern + end)


def check_quote(quote: str, claimed_page: int, pages: Sequence[str]) -> QuoteCheck:
    """Looks for a quote in the PDF. ``pages[0]`` is page 1."""
    needle = normalize(quote)
    if len(re.findall(r"\w+", needle)) < MIN_QUOTE_WORDS:
        return QuoteCheck(page=None, problem=QuoteProblem.TOO_SHORT)

    pattern = _find_pattern(needle)
    found = [number for number, page in enumerate(pages, 1) if pattern.search(normalize(page))]
    if not found:
        # The sentence may continue on the next page.
        found = [
            number
            for number, (page, following) in enumerate(zip(pages, pages[1:], strict=False), 1)
            if pattern.search(normalize(f"{page}\n{following}"))
        ]
    if not found:
        return QuoteCheck(page=None, problem=QuoteProblem.NOT_FOUND)

    return QuoteCheck(page=min(found, key=lambda number: abs(number - claimed_page)))


def check_item(item: ExtractedItem, pages: Sequence[str]) -> CheckedItem:
    result = check_quote(item.quote, item.page, pages)
    data = item.model_dump()
    if result.page is not None:
        data["page"] = result.page
    return CheckedItem(
        **data,
        verified=result.verified,
        problem=result.problem,
        page_corrected=result.verified and result.page != item.page,
    )


def check_extraction(extraction: PaperExtraction, pages: Sequence[str]) -> CheckedExtraction:
    """Checks every quote. Unverified items are kept and marked, never hidden."""
    return CheckedExtraction(
        **{
            name: [check_item(item, pages) for item in getattr(extraction, name)]
            for name in FIELD_NAMES
        }
    )


def _normalize_with_map(text: str) -> tuple[str, list[int]]:
    """normalize(text), plus for each character of the result the position in ``text`` it
    came from, so a match in the normalized text can be traced back to the original."""
    chars: list[str] = []
    origin: list[int] = []
    for index, char in enumerate(text):
        for out in unicodedata.normalize("NFKC", char.translate(_SAME_CHARACTER)):
            chars.append(out)
            origin.append(index)
    joined = "".join(chars)
    # Drop hyphens between letters (with the line break after them), as normalize() does.
    drop: set[int] = set()
    for match in _HYPHEN_IN_WORD.finditer(joined):
        drop.update(range(match.start(), match.end()))
    kept = [(c, o) for i, (c, o) in enumerate(zip(chars, origin, strict=True)) if i not in drop]
    # Collapse runs of white space into one space, and trim both ends.
    out_chars: list[str] = []
    out_origin: list[int] = []
    for char, index in kept:
        if char.isspace():
            if out_chars and out_chars[-1] != " ":
                out_chars.append(" ")
                out_origin.append(index)
            continue
        out_chars.append(char)
        out_origin.append(index)
    if out_chars and out_chars[-1] == " ":
        out_chars.pop()
        out_origin.pop()
    return "".join(out_chars), out_origin


def locate(quote: str, page_text: str) -> tuple[int, int] | None:
    """Where a quote is in one page's original text, as (start, end) character positions,
    for the highlight. None if it isn't on this page (for example when it runs onto the
    next page): the item can still be verified, it just can't be highlighted."""
    needle = normalize(quote)
    if not needle:
        return None
    text, origin = _normalize_with_map(page_text)
    match = _find_pattern(needle).search(text)
    if match is None or match.end() == match.start():
        return None
    return origin[match.start()], origin[match.end() - 1] + 1


def find_name(name: str, page_text: str) -> tuple[int, int] | None:
    """A model, dataset or metric name printed on the page as a whole word, for names that
    appear only in tables, where no full sentence can be quoted. Returns where it is."""
    if len(re.findall(r"\w", normalize(name))) < 2:
        return None  # one letter proves nothing
    return locate(name, page_text)
