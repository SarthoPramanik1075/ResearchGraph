"""The heading detector on small generated PDFs. Its accuracy on real papers is measured
with eval/score_headings.py."""

import hashlib

import pymupdf
from researchgraph_worker.jobs import work_once
from researchgraph_worker.pdf_text import read_layout
from researchgraph_worker.sections import find_sections

from .test_worker import FakeStorage, conn, new_paper, paper_state  # noqa: F401

BODY = "This sentence is ordinary body text that fills the page like a paper does"


def paper(*items) -> bytes:
    """items: ("h", text, size) for a bold heading line, ("p", text) for body text,
    ("runin", bold, rest) for a bold start of a paragraph on the same line."""
    with pymupdf.open() as document:
        page = document.new_page()
        y = 72
        for item in items:
            if y > 760:
                page, y = document.new_page(), 72
            if item[0] == "h":
                page.insert_text((72, y), item[1], fontsize=item[2], fontname="hebo")
                y += item[2] + 10
            elif item[0] == "runin":
                page.insert_text((72, y), item[1], fontsize=10, fontname="hebo")
                width = pymupdf.get_text_length(item[1] + " ", fontname="hebo", fontsize=10)
                page.insert_text((72 + width, y), item[2], fontsize=10, fontname="helv")
                y += 14
            else:
                for _ in range(3):
                    page.insert_text((72, y), item[1], fontsize=10, fontname="helv")
                    y += 14
        return document.tobytes()


def sections_of(data: bytes):
    with pymupdf.open(stream=data, filetype="pdf") as document:
        return [(s.name, s.level, s.page) for s in find_sections(document)]


NUMBERED = paper(
    ("h", "Abstract", 12),
    ("p", BODY),
    ("h", "1 Introduction", 12),
    ("p", BODY),
    ("h", "2 Method", 12),
    ("p", BODY),
    ("h", "2.1 Training", 11),
    ("p", BODY),
    ("runin", "Data augmentation.", "We flip and crop every image at random."),
    ("p", BODY),
    ("h", "Figure 1: Overview of the model", 10),
    ("h", "2.1.1 A detail", 10),
    ("h", "3 Results", 12),
    ("p", BODY),
    ("h", "References", 12),
    ("p", BODY),
)


def test_finds_numbered_sections_and_their_levels():
    assert sections_of(NUMBERED) == [
        ("Abstract", 1, 1),
        ("1 Introduction", 1, 1),
        ("2 Method", 1, 1),
        ("2.1 Training", 2, 1),
        ("3 Results", 1, 1),
        ("References", 1, 1),
    ]


def test_skips_bold_paragraph_starts_captions_and_deeper_levels():
    names = [name for name, _, _ in sections_of(NUMBERED)]
    assert not any(n.startswith(("Data augmentation", "Figure", "2.1.1")) for n in names)


def test_roman_numerals_make_letters_sub_sections():
    data = paper(
        ("h", "I. INTRODUCTION", 11),
        ("p", BODY),
        ("h", "II. METHOD", 11),
        ("p", BODY),
        ("h", "A. The Encoder", 11),
        ("p", BODY),
        ("h", "III. RESULTS", 11),
        ("p", BODY),
    )
    assert [(n, lv) for n, lv, _ in sections_of(data)] == [
        ("I. INTRODUCTION", 1),
        ("II. METHOD", 1),
        ("A. The Encoder", 2),
        ("III. RESULTS", 1),
    ]


def test_without_clear_headings_it_finds_nothing():
    data = paper(("p", BODY), ("runin", "Note.", "Only a bold start."), ("p", BODY))
    assert sections_of(data) == []


def test_sections_are_part_of_the_layout():
    layout = read_layout(NUMBERED)
    assert [s.name for s in layout.sections][:2] == ["Abstract", "1 Introduction"]
    assert all(s.y > 0 for s in layout.sections)


def test_the_worker_stores_the_sections(conn):  # noqa: F811
    paper_id, path = new_paper(conn, NUMBERED)
    work_once(conn, FakeStorage({path: NUMBERED}))
    assert paper_state(conn, paper_id) == ("ready", None)
    sections = conn.execute(
        "select sections from paper_texts where sha256 = %s",
        [hashlib.sha256(NUMBERED).hexdigest()],
    ).fetchone()[0]
    assert [s["name"] for s in sections] == [
        "Abstract",
        "1 Introduction",
        "2 Method",
        "2.1 Training",
        "3 Results",
        "References",
    ]
    assert sections[3] == {"name": "2.1 Training", "level": 2, "page": 1, "y": sections[3]["y"]}
