"""Reads the text of a PDF, one string per page, with the position of every line."""

import hashlib
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from .sections import Section, find_sections

# Stored with the text, so text read by an older reader can be found and read again.
# /2: sections (headings) are found too. /3: bold code keywords are not headings.
PARSER_VERSION = f"pymupdf-{pymupdf.VersionBind}/3"


class PdfError(Exception):
    """The PDF cannot be used. The message is safe to show to the user."""


@dataclass(frozen=True)
class Page:
    text: str
    # In PDF points (1/72 inch), as PyMuPDF reports them; positions use the same units.
    width: float
    height: float


@dataclass(frozen=True)
class Line:
    """One line of text: where it is drawn, and where its text is in its page's text."""

    page: int  # 1 is the first page
    x0: float
    y0: float
    x1: float
    y1: float
    # page_text[start:end] is this line's text.
    start: int
    end: int


@dataclass(frozen=True)
class PaperLayout:
    file_hash: str
    pages: tuple[Page, ...]
    lines: tuple[Line, ...]
    # Headings found, in reading order. Empty when unsure.
    sections: tuple[Section, ...] = ()


@dataclass(frozen=True)
class PaperText:
    # Identifies this exact file, so results can be cached per file. A DOI would
    # not work: the arXiv and publisher versions have different pages.
    file_hash: str
    # pages[0] is page 1.
    pages: tuple[str, ...]


def read_pdf(path: Path) -> PaperText:
    return read_pdf_bytes(path.read_bytes())


def read_pdf_bytes(data: bytes) -> PaperText:
    layout = read_layout(data)
    return PaperText(file_hash=layout.file_hash, pages=tuple(p.text for p in layout.pages))


def read_layout(data: bytes) -> PaperLayout:
    try:
        document = pymupdf.open(stream=data, filetype="pdf")
    except (pymupdf.FileDataError, pymupdf.EmptyFileError) as error:
        raise PdfError("This file is not a readable PDF.") from error

    pages: list[Page] = []
    lines: list[Line] = []
    with document:
        if document.needs_pass:
            raise PdfError("This PDF is protected by a password.")
        for number, page in enumerate(document, start=1):
            text = _read_page(page, number, lines)
            pages.append(Page(text, round(page.rect.width, 2), round(page.rect.height, 2)))
        if not any(page.text.strip() for page in pages):
            raise PdfError("This PDF has no text. It may be a scan, which is not supported.")
        sections = tuple(find_sections(document))

    return PaperLayout(hashlib.sha256(data).hexdigest(), tuple(pages), tuple(lines), sections)


def _read_page(page: pymupdf.Page, number: int, lines: list[Line]) -> str:
    """The page's text, built line by line exactly as page.get_text() builds it (checked on
    the eval papers), so a quote found in the text can be traced to the lines it is on."""
    parts: list[str] = []
    length = 0
    content = page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)
    for block in content["blocks"]:
        for line in block.get("lines", ()):
            text = "".join(span["text"] for span in line["spans"])
            if not text:
                continue
            body = text.removesuffix("\n")
            x0, y0, x1, y1 = (round(value, 1) for value in line["bbox"])
            lines.append(Line(number, x0, y0, x1, y1, length, length + len(body)))
            parts.append(body + "\n")
            length += len(body) + 1
    return "".join(parts)
