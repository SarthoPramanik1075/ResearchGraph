"""Reading and writing BibTeX.

Reading keeps what the file says. Names are split on " and " before LaTeX is turned into
plain text, so braced names such as {Google Research} stay one name. Writing escapes
what LaTeX would change, so exporting and importing again gives back the same papers.
"""

import logging
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field

import bibtexparser
from bibtexparser.model import Entry
from pylatexenc.latex2text import LatexNodes2Text

from researchgraph_api.identifiers import parse_identifier

# The same settings bibtexparser's own decoder uses: math such as $x^2$ is kept as typed.
_decoder = LatexNodes2Text(math_mode="verbatim", keep_braced_groups=False)

MAX_TAGS = 20
MAX_TAG_LENGTH = 40

# BibTeX entry type -> our paper type (OpenAlex's names).
_TYPES = {
    "article": "article",
    "inproceedings": "conference-paper",
    "conference": "conference-paper",
    "incollection": "book-chapter",
    "inbook": "book-chapter",
    "phdthesis": "dissertation",
    "mastersthesis": "dissertation",
    "thesis": "dissertation",
    "book": "book",
    "techreport": "report",
}
# Our paper type -> BibTeX entry type and the field that names the venue.
_EXPORT_TYPES = {
    "article": ("article", "journal"),
    "review": ("article", "journal"),
    "conference-paper": ("inproceedings", "booktitle"),
    "book-chapter": ("incollection", "booktitle"),
    "dissertation": ("phdthesis", "school"),
    "book": ("book", "publisher"),
    "report": ("techreport", "institution"),
}
_VENUE_FIELDS = ("journal", "booktitle", "school", "institution", "publisher", "howpublished")


@dataclass
class BibEntry:
    """One paper as the file describes it. Empty fields are None or empty lists."""

    key: str
    title: str | None = None
    authors: list[str] = field(default_factory=list)
    year: int | None = None
    venue: str | None = None
    type: str | None = None
    doi: str | None = None
    arxiv_id: str | None = None
    openalex_id: str | None = None
    abstract: str | None = None
    tags: list[str] = field(default_factory=list)


@dataclass
class Problem:
    """An entry that couldn't be imported, and why, in words for the user."""

    entry: str
    reason: str


# --- Reading ---------------------------------------------------------------------------


def _split_top_level(text: str, separator: re.Pattern[str]) -> list[str]:
    """Split where `separator` matches outside braces."""
    parts, depth, start, i = [], 0, 0, 0
    while i < len(text):
        char = text[i]
        if char == "\\":
            i += 2  # skip escaped characters such as \{
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth = max(depth - 1, 0)
        elif depth == 0 and (match := separator.match(text, i)):
            parts.append(text[start:i])
            start = i = match.end()
            continue
        i += 1
    parts.append(text[start:])
    return parts


_AND = re.compile(r"\s+and\s+", re.I)
_COMMA = re.compile(r",")


def _text(raw: str | None) -> str | None:
    if raw is None:
        return None
    text = " ".join(_decoder.latex_to_text(raw).split())
    return text or None


def _name(raw: str) -> str | None:
    """ "He, Kaiming" -> "Kaiming He". "{Google, Inc.}" stays as it is."""
    parts = [p.strip() for p in _split_top_level(raw, _COMMA)]
    if len(parts) == 2:  # Last, First
        parts = [parts[1], parts[0]]
    elif len(parts) == 3:  # Last, Jr, First
        parts = [parts[2], parts[0], parts[1]]
    return _text(" ".join(p for p in parts if p))


def _year(fields: dict[str, str]) -> int | None:
    for name in ("year", "date"):
        # Not inside a longer number, but "2019a" (a second 2019 paper) counts.
        if match := re.search(r"(?<!\d)(1\d{3}|2\d{3})(?!\d)", fields.get(name, "")):
            return int(match.group(1))
    return None


def _ids(fields: dict[str, str]) -> tuple[str | None, str | None, str | None]:
    doi = arxiv = openalex = None
    for name in ("doi", "url"):
        # Some tools write a_b as a\_b; the DOI itself has no backslash.
        found = parse_identifier(fields.get(name, "").strip("{} ").replace("\\_", "_"))
        if found and found.kind == "doi":
            doi = found.value
            break
    # arXiv: eprint (biblatex, DBLP), a URL, or Google Scholar's
    # journal = {arXiv preprint arXiv:1512.03385}.
    candidates = [fields.get("eprint", ""), fields.get("url", "")]
    if match := re.search(r"arxiv:\s*(\S+)", fields.get("journal", ""), re.I):
        candidates.append(match.group(1))
    for candidate in candidates:
        found = parse_identifier(candidate.strip("{} "))
        if found and found.kind == "arxiv":
            arxiv = found.value
            break
    found = parse_identifier(fields.get("openalex", "").strip("{} "))
    if found and found.kind == "openalex":
        openalex = found.value
    return doi, arxiv, openalex


def clean_tags(tags: Iterable[str]) -> list[str]:
    """Trimmed, at most MAX_TAGS, and the same tag in another case only once."""
    kept: list[str] = []
    for tag in tags:
        tag = " ".join(tag.split())
        if tag and len(tag) <= MAX_TAG_LENGTH and tag.casefold() not in map(str.casefold, kept):
            kept.append(tag)
    return kept[:MAX_TAGS]


def _entry(entry: Entry) -> BibEntry:
    fields = {f.key.lower(): str(f.value) for f in entry.fields}
    doi, arxiv, openalex = _ids(fields)
    venue = next((_text(fields[name]) for name in _VENUE_FIELDS if fields.get(name)), None)
    work_type = _TYPES.get(entry.entry_type.lower())
    if work_type is None and arxiv:
        work_type = "preprint"
    keywords = _text(fields.get("keywords")) or ""
    return BibEntry(
        key=entry.key,
        title=(_text(fields.get("title")) or "")[:1000] or None,
        authors=[
            name
            for raw in _split_top_level(fields.get("author", ""), _AND)
            if raw.strip() and (name := _name(raw))
        ],
        year=_year(fields),
        venue=venue,
        type=work_type,
        doi=doi,
        arxiv_id=arxiv,
        openalex_id=openalex,
        abstract=_text(fields.get("abstract")),
        tags=clean_tags(re.split(r"[,;]", keywords)),
    )


def parse_bibtex(text: str) -> tuple[list[BibEntry], list[Problem]]:
    # bibtexparser logs every broken entry; we report them to the user instead.
    logging.getLogger("bibtexparser").setLevel(logging.ERROR)
    library = bibtexparser.parse_string(text)
    entries = [_entry(e) for e in library.entries]
    problems = []
    for block in library.failed_blocks:
        recovered = getattr(block, "ignore_error_block", None)
        if isinstance(recovered, Entry):
            # The same key twice (common in Google Scholar exports): still a paper.
            entries.append(_entry(recovered))
        else:
            problems.append(
                Problem(
                    f"line {block.start_line + 1}",
                    "This entry couldn't be read. A brace or quote may be missing.",
                )
            )
    return entries, problems


# --- Writing ---------------------------------------------------------------------------


def _escape(text: str) -> str:
    """Make text safe inside {...}, so that reading it back gives the same text."""
    text = text.replace("\\", "\x00")
    for char in "{}&%$#_":
        text = text.replace(char, "\\" + char)
    text = text.replace("~", r"\textasciitilde{}")
    # LaTeX turns -- and --- into dashes; an empty group between them prevents it.
    text = re.sub(r"-(?=-)", "-{}", text)
    return text.replace("\x00", r"\textbackslash{}")


def _escape_name(name: str) -> str:
    escaped = _escape(name)
    # Braces keep a comma or "and" inside a name from splitting it.
    if "," in name or re.search(r"\band\b", name, re.I):
        return "{" + escaped + "}"
    return escaped


def _ascii_word(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", plain.lower())


_SMALL_WORDS = {"a", "an", "the", "on", "of", "for", "and", "in", "to", "with", "from", "towards"}


def _key(paper: dict, taken: set[str]) -> str:
    """he2015deep: first author's last name, year, first important word of the title."""
    last = _ascii_word(paper["authors"][0].split()[-1]) if paper["authors"] else ""
    words = [_ascii_word(w) for w in (paper["title"] or "").split()]
    word = next((w for w in words if w and w not in _SMALL_WORDS), "")
    base = f"{last or 'paper'}{paper['year'] or ''}{word}"
    key, n = base, 0
    while key in taken:
        key = base + "abcdefghijklmnopqrstuvwxyz"[n % 26] * (n // 26 + 1)
        n += 1
    taken.add(key)
    return key


def to_bibtex(papers: Iterable[dict]) -> str:
    """papers: rows of the papers table."""
    taken: set[str] = set()
    blocks = []
    for paper in papers:
        entry_type, venue_field = _EXPORT_TYPES.get(paper["type"] or "", ("misc", "howpublished"))
        fields: list[tuple[str, str]] = [("title", _escape(paper["title"]))]
        if paper["authors"]:
            fields.append(("author", " and ".join(_escape_name(a) for a in paper["authors"])))
        if paper["year"]:
            fields.append(("year", str(paper["year"])))
        if paper["venue"]:
            fields.append((venue_field, _escape(paper["venue"])))
        # Identifiers are written as they are: tools read them literally.
        if paper["doi"]:
            fields.append(("doi", paper["doi"]))
        if paper["arxiv_id"]:
            fields += [("eprint", paper["arxiv_id"]), ("archiveprefix", "arXiv")]
        if paper["abstract"]:
            fields.append(("abstract", _escape(paper["abstract"])))
        if paper["tags"]:
            fields.append(("keywords", ", ".join(_escape(t) for t in paper["tags"])))
        if paper["openalex_id"]:
            fields.append(("openalex", paper["openalex_id"]))
        body = ",\n".join(f"  {name} = {{{value}}}" for name, value in fields)
        blocks.append(f"@{entry_type}{{{_key(paper, taken)},\n{body},\n}}\n")
    return "\n".join(blocks)
