"""Finds the section headings of a paper from how they are printed. See docs/PLAN.md.

A guess, measured with eval/score_headings.py on 10 papers whose headings a person checked.
Only levels 1 (sections) and 2 (sub-sections) are kept. When unsure, it finds nothing:
an empty list is better than wrong sections.

The rules are general (numbering, font, standard section names), never tuned to one paper.
"""

import re
from collections import Counter
from dataclasses import dataclass

import pymupdf

# Section names papers use without a number.
KNOWN = {
    "abstract",
    "references",
    "bibliography",
    "acknowledgments",
    "acknowledgements",
    "acknowledgment",
    "acknowledgement",
    "appendix",
    "appendices",
    "limitations",
    "ethicsstatement",
    "broaderimpact",
    "contents",
    "keywords",
    "ccsconcepts",
    "indexterms",
}
NUMBER = re.compile(r"^(?:[0-9]+(?:\.[0-9]+)*|[A-Z](?:\.[0-9]+)*|[IVX]+)\.?$")
# The words after the number start with a capital, a digit or a bracket: "F has only a
# single layer" is a sentence, not section F.
NUMBERED = re.compile(
    r"^(?P<num>(?:[0-9]+(?:\.[0-9]+)*|[A-Z](?:\.[0-9]+)*|[IVX]+)\.?)\s+(?P<rest>[A-Z0-9(].*)$"
)
# Fonts for formulas: a line set in them is mathematics, not a heading.
MATH_FONTS = ("cmmi", "cmsy", "cmex", "msbm", "msam", "rsfs", "eufm", "cmr")
CAPTION = re.compile(r"^(fig\.?|figure|table|algorithm|listing)\s*[0-9IVX]", re.I)
MAX_WORDS = 14
# Fewer than this, and the guess is too thin to trust.
MIN_HEADINGS = 3


@dataclass(frozen=True)
class Section:
    name: str
    level: int  # 1 section, 2 sub-section
    page: int  # 1 is the first page
    y: float  # top of the heading on its page, in PDF points


@dataclass
class _Line:
    page: int
    text: str
    size: float
    bold: bool
    italic: bool
    font: str
    y0: float
    y1: float
    block: int
    page_height: float


def find_sections(document: pymupdf.Document) -> list[Section]:
    lines = _lines(document)
    if not lines:
        return []
    body_size, body_font = _body_style(document)
    repeated = _repeated_texts(lines)
    candidates = [
        c
        for c in _merge_wrapped(_merge_numbers(lines))
        if not (c.text in repeated and _near_edge(c))
        and _looks_like_heading(c, body_size, body_font)
    ]
    candidates = _drop_front_matter(candidates)
    candidates = _drop_table_rows(candidates)
    sections = _assign_levels(candidates)
    if len(sections) < MIN_HEADINGS:
        return []
    return sections


def _lines(document: pymupdf.Document) -> list[_Line]:
    out: list[_Line] = []
    for page in document:
        content = page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)
        for block_number, block in enumerate(content["blocks"]):
            for line in block.get("lines", ()):
                spans = [s for s in line["spans"] if s["text"].strip()]
                if not spans:
                    continue
                text = " ".join("".join(s["text"] for s in line["spans"]).split())
                # Style from the spans with letters: a section number may be set differently.
                styled = [s for s in spans if re.search("[A-Za-z]", s["text"])] or spans
                sizes = {round(s["size"], 1) for s in styled}
                bolds = {_is_bold(s) for s in styled}
                families = {_family(s["font"]) for s in styled}
                out.append(
                    _Line(
                        page=page.number + 1,
                        text=text,
                        # Mixed sizes in one font are small capitals ("INTRODUCTION"
                        # with smaller capitals); mixed fonts and sizes are not a heading.
                        size=max(sizes)
                        if max(sizes) - min(sizes) <= 0.5 or len(families) == 1
                        else -1,
                        # Mixed bold and regular: a bold start of a paragraph, not a heading.
                        bold=bolds == {True},
                        italic=all(_is_italic(s) for s in styled),
                        font=_family(styled[0]["font"]) if len(bolds) == 1 else "",
                        y0=line["bbox"][1],
                        y1=line["bbox"][3],
                        block=block_number,
                        page_height=page.rect.height,
                    )
                )
                if len(bolds) > 1:
                    out[-1].size = -1
    return out


def _is_bold(span: dict) -> bool:
    font = span["font"].lower()
    return bool(span["flags"] & 16) or any(w in font for w in ("bold", "medi", "black", "semib"))


def _is_italic(span: dict) -> bool:
    font = span["font"].lower()
    return bool(span["flags"] & 2) or "ital" in font or "oblique" in font


def _family(font: str) -> str:
    """'NimbusRomNo9L-Medi' -> 'nimbusromno9l'; 'SFSX0900' -> 'sfsx'."""
    return re.sub(r"[-+].*$|[0-9]+$", "", font.split("+")[-1]).lower()


def _body_style(document: pymupdf.Document) -> tuple[float, str]:
    """The size and font most characters use."""
    sizes: Counter[float] = Counter()
    fonts: Counter[str] = Counter()
    for page in document:
        for block in page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]:
            for line in block.get("lines", ()):
                for span in line["spans"]:
                    sizes[round(span["size"], 1)] += len(span["text"])
                    fonts[_family(span["font"])] += len(span["text"])
    return sizes.most_common(1)[0][0], fonts.most_common(1)[0][0]


def _repeated_texts(lines: list[_Line]) -> set[str]:
    """Running headers and footers: the same short text near the top or bottom edge of
    3 or more pages. ("Outlook" headings repeat too, but inside the page.)"""
    pages_with: dict[str, set[int]] = {}
    for line in lines:
        if len(line.text) < 80 and _near_edge(line):
            pages_with.setdefault(line.text, set()).add(line.page)
    return {text for text, pages in pages_with.items() if len(pages) >= 3}


def _near_edge(line: _Line) -> bool:
    return line.y1 < 72 or line.y0 > line.page_height - 72


def _merge_numbers(lines: list[_Line]) -> list[_Line]:
    """'3.2' and 'Training' printed side by side are one heading: '3.2 Training'."""
    out: list[_Line] = []
    skip = False
    for line, following in zip(lines, [*lines[1:], None], strict=True):
        if skip:
            skip = False
            continue
        if (
            following is not None
            and NUMBER.match(line.text)
            and following.page == line.page
            and abs(following.y0 - line.y0) < 3
            and following.size > 0
            and NUMBERED.match(f"{line.text} {following.text}")
        ):
            out.append(_Line(**{**following.__dict__, "text": f"{line.text} {following.text}"}))
            skip = True
        else:
            out.append(line)
    return out


def _merge_wrapped(lines: list[_Line]) -> list[_Line]:
    """A heading that wraps onto a second line, set in the same style, right below.
    Some PDFs put each line of a heading in its own block, so the next block counts too."""
    out: list[_Line] = []
    for line in lines:
        previous = out[-1] if out else None
        if (
            previous is not None
            and previous.page == line.page
            and (
                line.block == previous.block
                or (line.block == previous.block + 1 and _emphasised(line))
            )
            and previous.size > 0
            and line.size == previous.size
            and line.bold == previous.bold
            and line.font == previous.font
            and 0 <= line.y0 - previous.y1 < (previous.y1 - previous.y0)
            and not NUMBERED.match(line.text)
            and not previous.text.endswith((".", ":", ";", ","))
            and len((previous.text + " " + line.text).split()) <= MAX_WORDS
            and _emphasised(previous)
        ):
            out[-1] = _Line(
                **{
                    **previous.__dict__,
                    "text": f"{previous.text} {line.text}",
                    "y1": line.y1,
                    "block": line.block,
                }
            )
        else:
            out.append(line)
    return out


def _emphasised(line: _Line) -> bool:
    letters = re.sub(r"[^A-Za-z]", "", line.text)
    return line.bold or (len(letters) >= 4 and letters.isupper())


def _looks_like_heading(line: _Line, body_size: float, body_font: str) -> bool:
    text = line.text
    if line.size <= 0 or len(text) > 100 or len(text.split()) > MAX_WORDS:
        return False
    if not re.search("[A-Za-z]{3}", text) or CAPTION.match(text) or text.startswith("arXiv:"):
        return False
    if text.endswith((".", ",", ";", ":", "-")) or re.search(r"[=≈≤≥|]", text):
        return False
    if line.font.startswith(MATH_FONTS):
        return False
    # Smaller than the body text: tables, footnotes, a table of contents.
    if line.size < body_size - 1.2:
        return False
    letters = re.sub(r"[^A-Za-z]", "", NUMBERED.sub(r"\g<rest>", text))
    capitals = len(letters) >= 4 and letters.isupper()
    bigger = line.size >= body_size + 0.8
    other_font = bool(line.font) and line.font != body_font
    numbered = bool(NUMBERED.match(text))
    known = _key(text) in KNOWN
    if line.bold or bigger:
        return True
    # Same size and not bold: only with a number or a standard name, and set apart
    # by capitals, another font, or (with a number) italics, as IEEE sub-sections are.
    return (numbered or known) and (capitals or other_font or (numbered and line.italic))


def _drop_front_matter(candidates: list[_Line]) -> list[_Line]:
    """The title, authors and affiliations come before the first real heading on page 1."""
    first = next(
        (
            c
            for c in candidates
            if c.page == 1
            and (
                _key(c.text) in {"abstract", "introduction", "contents"}
                or re.match(r"^(1|I)\.?\s+\S", c.text)
            )
        ),
        None,
    )
    if first is None:
        return [c for c in candidates if c.page != 1]
    return [c for c in candidates if c.page != 1 or c.y0 >= first.y0 - 1]


def _drop_table_rows(candidates: list[_Line]) -> list[_Line]:
    """Three or more 'headings' side by side are a table's header row."""
    rows = Counter((c.page, round(c.y0)) for c in candidates)
    return [c for c in candidates if rows[(c.page, round(c.y0))] < 3]


def _assign_levels(candidates: list[_Line]) -> list[Section]:
    numbered = [c for c in candidates if NUMBERED.match(c.text) and _key(c.text) not in KNOWN]
    roman = any(re.match(r"^(II|III|IV|V|VI)\.?\s", c.text) for c in numbered)
    sections: list[Section] = []

    if len(numbered) >= MIN_HEADINGS:
        # A numbered paper: the numbers say the level.
        top_size = max((c.size for c in numbered if _number_level(c.text, roman) == 1), default=0.0)
        for c in candidates:
            if c in numbered:
                level = _number_level(c.text, roman)
            elif _key(c.text) in KNOWN or (
                # Headings start with a capital: bold code keywords such as "else" in
                # pseudocode don't.
                top_size and c.size >= top_size - 0.3 and c.text[:1].isupper()
            ):
                level = 1  # "References", or an unnumbered heading as big as a section's
            else:
                continue  # unnumbered and smaller: a paragraph title, not a section
            if level <= 2:
                sections.append(Section(c.text, level, c.page, round(c.y0, 1)))
        return sections

    # No numbers: the biggest heading style is level 1, the next level 2.
    styles = sorted({(c.size, c.bold) for c in candidates}, reverse=True)
    for c in candidates:
        level = 1 if _key(c.text) in KNOWN else styles.index((c.size, c.bold)) + 1
        if level <= 2:
            sections.append(Section(c.text, level, c.page, round(c.y0, 1)))
    return sections


def _number_level(text: str, roman: bool) -> int:
    match = NUMBERED.match(text)
    assert match is not None
    number = match["num"].rstrip(".")
    if re.fullmatch(r"[IVX]+", number) and (roman or len(number) > 1):
        return 1
    if re.fullmatch(r"[A-Z]", number):
        # A, B, C: sub-sections under Roman numerals; elsewhere, appendix sections.
        return 2 if roman else 1
    if re.fullmatch(r"[A-Z](\.[0-9]+)+", number):
        return 1 + number.count(".")
    if re.fullmatch(r"[0-9]+", number):
        return 3 if roman else 1
    return 1 + number.count(".")


def _key(text: str) -> str:
    """'4 Results' -> 'results'; 'ACKNOWLEDGMENTS' -> 'acknowledgments'."""
    rest = NUMBERED.sub(r"\g<rest>", text) if NUMBERED.match(text) else text
    return re.sub(r"[^a-z]", "", rest.lower())
