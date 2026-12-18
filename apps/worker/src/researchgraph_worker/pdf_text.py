"""Reads the text of a PDF, one string per page."""

import hashlib
from dataclasses import dataclass
from pathlib import Path

import pymupdf


class PdfError(Exception):
    """The PDF cannot be used. The message is safe to show to the user."""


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
    try:
        document = pymupdf.open(stream=data, filetype="pdf")
    except (pymupdf.FileDataError, pymupdf.EmptyFileError) as error:
        raise PdfError("This file is not a readable PDF.") from error

    with document:
        if document.needs_pass:
            raise PdfError("This PDF is protected by a password.")
        pages = tuple(page.get_text() for page in document)

    if not any(page.strip() for page in pages):
        raise PdfError("This PDF has no text. It may be a scan, which is not supported.")

    return PaperText(file_hash=hashlib.sha256(data).hexdigest(), pages=pages)
