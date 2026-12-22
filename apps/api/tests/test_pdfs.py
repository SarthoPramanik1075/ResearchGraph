"""Checking PDFs and finding which paper they are."""

import pytest
from researchgraph_api.identifiers import Identifier
from researchgraph_api.pdfs import (
    MAX_PDF_BYTES,
    PdfError,
    inspect_pdf,
    title_from_file_name,
    title_in_text,
)

from .helpers import make_pdf


def test_a_readable_pdf():
    info = inspect_pdf(make_pdf("Hello", title="A Proper Paper Title"), "x.pdf")
    assert info.pages == 1
    assert "Hello" in info.text
    assert info.metadata_title == "A Proper Paper Title"
    assert info.candidates == []


@pytest.mark.parametrize(
    ("data", "status", "message"),
    [
        (b"hello, not a pdf", 422, "This file isn't a PDF."),
        (b"%PDF-1.7 broken", 422, "This PDF is damaged and can't be opened."),
        (make_pdf("x", password="secret"), 422, "This PDF is protected by a password."),
        (b"%PDF-" + b"0" * MAX_PDF_BYTES, 413, "This PDF is over 20 MB."),
    ],
)
def test_bad_files(data, status, message):
    with pytest.raises(PdfError) as error:
        inspect_pdf(data, "x.pdf")
    assert error.value.status == status
    assert error.value.message.startswith(message)


def test_ids_from_the_file_name_the_arxiv_stamp_and_printed_dois():
    data = make_pdf(
        "arXiv:1512.03385v1 [cs.CV] 10 Dec 2015",
        "Published version: https://doi.org/10.1109/CVPR.2016.90.",
        "Also cites 10.1000/a, 10.1000/b and 10.1000/c",
    )
    info = inspect_pdf(data, "1706.03762v7.pdf")
    assert info.candidates == [
        Identifier("arxiv", "1706.03762"),
        Identifier("arxiv", "1512.03385"),
        Identifier("doi", "10.1109/cvpr.2016.90"),
        Identifier("doi", "10.1000/a"),
        Identifier("doi", "10.1000/b"),
    ]  # the first 3 DOIs only: later ones are usually cited papers


def test_titles_are_found_across_lines_hyphens_and_ligatures():
    text = "Deep Resid-\nual Learning for Image\nRecognition\nKaiming He"
    assert title_in_text("Deep Residual Learning for Image Recognition", text)
    assert title_in_text("Image classification", "Image classiﬁcation with CNNs")
    assert not title_in_text("Attention Is All You Need", text)
    assert not title_in_text("Short", "Short")  # too short to prove anything


def test_junk_metadata_titles_are_ignored():
    for junk in ["Microsoft Word - draft.docx", "untitled", "main.tex", "Doc"]:
        assert inspect_pdf(make_pdf("x", title=junk), "x.pdf").metadata_title is None


def test_titles_from_file_names():
    assert title_from_file_name("my_great-paper_v2.pdf") == "my great-paper v2"
    assert title_from_file_name("___.pdf") == "Untitled PDF"
