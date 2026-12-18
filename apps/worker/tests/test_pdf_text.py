import pymupdf
import pytest
from researchgraph_worker.pdf_text import PdfError, read_pdf_bytes


def make_pdf(*pages: str, **save_options) -> bytes:
    with pymupdf.open() as document:
        for text in pages:
            document.new_page().insert_text((72, 72), text)
        return document.tobytes(**save_options)


def test_reads_each_page_separately():
    paper = read_pdf_bytes(make_pdf("First page text", "Second page text"))
    assert [page.strip() for page in paper.pages] == ["First page text", "Second page text"]


def test_hash_identifies_the_exact_file():
    data = make_pdf("Some text")
    assert read_pdf_bytes(data).file_hash == read_pdf_bytes(data).file_hash
    assert read_pdf_bytes(data).file_hash != read_pdf_bytes(make_pdf("Other text")).file_hash


@pytest.mark.parametrize("data", [b"", b"this is not a pdf"])
def test_rejects_files_that_are_not_pdfs(data):
    with pytest.raises(PdfError, match="not a readable PDF"):
        read_pdf_bytes(data)


def test_rejects_password_protected_pdfs():
    data = make_pdf("Secret", encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="pw", owner_pw="own")
    with pytest.raises(PdfError, match="password"):
        read_pdf_bytes(data)


def test_rejects_pdfs_without_text():
    with pytest.raises(PdfError, match="no text"):
        read_pdf_bytes(make_pdf(""))
