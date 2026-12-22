"""Checking an uploaded PDF, and finding which paper it is.

A paper's identity is only taken from OpenAlex when the PDF confirms it: the OpenAlex
title must appear in the first pages. Otherwise we use the PDF's own title or the file
name, and say so, instead of guessing.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import PurePath

import pymupdf

from researchgraph_api.identifiers import Identifier, parse_identifier

MAX_PDF_BYTES = 20 * 1024 * 1024
# Each user's PDFs together, across all their projects (decided 2026-12-23).
ALLOWANCE_BYTES = 50 * 1024 * 1024

_ARXIV_STAMP = re.compile(
    r"arXiv:\s*(\d{4}\.\d{4,5}|[a-z][a-z-]*(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?", re.I
)
_DOI_IN_TEXT = re.compile(r"\b10\.\d{4,9}/[^\s\"<>]+")
# How many DOIs from the first page to try: later ones are usually cited papers.
_MAX_DOIS = 3


class PdfError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


@dataclass
class PdfInfo:
    pages: int
    # The first two pages as plain text, for finding IDs and confirming titles.
    text: str
    metadata_title: str | None
    metadata_authors: list[str]
    candidates: list[Identifier] = field(default_factory=list)


def _normalise(text: str) -> str:
    # NFKC turns ligatures such as "ﬁ" into "fi", so "classiﬁcation" still matches.
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKC", text).casefold())


def title_in_text(title: str, text: str) -> bool:
    """Does the title appear in the text, ignoring case, spaces, hyphens and line breaks?"""
    wanted = _normalise(title)
    return len(wanted) >= 10 and wanted in _normalise(text)


def _plausible_title(title: str | None) -> str | None:
    if not title:
        return None
    title = " ".join(title.split())
    junk = re.compile(
        r"^(untitled|microsoft word|document\d*|slide\d*)\b|\.(docx?|tex|pdf|dvi)$", re.I
    )
    return title if len(title) >= 8 and not junk.search(title) else None


def title_from_file_name(file_name: str) -> str:
    stem = PurePath(file_name).stem
    return " ".join(re.sub(r"[_]+", " ", stem).split())[:1000] or "Untitled PDF"


def inspect_pdf(data: bytes, file_name: str) -> PdfInfo:
    """Raises PdfError if the bytes are not a readable PDF."""
    if len(data) > MAX_PDF_BYTES:
        raise PdfError(413, "This PDF is over 20 MB.")
    if not data.startswith(b"%PDF-"):
        raise PdfError(422, "This file isn't a PDF.")
    try:
        document = pymupdf.open(stream=data, filetype="pdf")
    except (pymupdf.FileDataError, RuntimeError, ValueError):
        raise PdfError(422, "This PDF is damaged and can't be opened.") from None
    with document:
        if document.needs_pass:
            raise PdfError(422, "This PDF is protected by a password. Upload a copy without one.")
        if document.page_count == 0:
            raise PdfError(422, "This PDF has no pages.")
        text = "\n".join(document[i].get_text() for i in range(min(2, document.page_count)))
        metadata = document.metadata or {}
        pages = document.page_count

    authors = [a.strip() for a in re.split(r";|,| and ", metadata.get("author") or "") if a.strip()]
    info = PdfInfo(
        pages=pages,
        text=text,
        metadata_title=_plausible_title(metadata.get("title")),
        metadata_authors=authors[:50],
    )

    # Most likely first: the file name (arXiv names downloads 1512.03385v1.pdf),
    # then arXiv's stamp in the margin, then DOIs printed on the first pages.
    seen: set[Identifier] = set()

    def consider(found: Identifier | None) -> None:
        if found and found.kind != "openalex" and found not in seen:
            seen.add(found)
            info.candidates.append(found)

    consider(parse_identifier(PurePath(file_name).stem))
    for match in _ARXIV_STAMP.finditer(text):
        consider(parse_identifier(match.group(1)))
    for raw in _DOI_IN_TEXT.findall(text)[:_MAX_DOIS]:
        consider(parse_identifier(raw.rstrip(".,;:)]}")))
    return info
