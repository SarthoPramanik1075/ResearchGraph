"""Finding free PDFs online, with fake websites (no real downloads)."""

import hashlib

import httpx
import psycopg
import pymupdf
import pytest
from researchgraph_worker.free_pdfs import (
    MAX_BYTES,
    USER_AGENT,
    FreePdfFinder,
    TryLater,
    candidates,
)
from researchgraph_worker.jobs import NO_FREE_PDF, work_once

from .test_worker import FakeStorage, conn, jobs_waiting, new_paper, paper_state  # noqa: F401

TITLE = "Deep Residual Learning for Image Recognition"


def paper_pdf(title: str = TITLE, body: str = "We present a residual learning framework.") -> bytes:
    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((72, 72), title)
        page.insert_text((72, 100), body)
        return document.tobytes()


REPOSITORY = {"url": "https://repo.example.org/resnet.pdf", "kind": "repository"}
PUBLISHER = {"url": "https://publisher.example.com/resnet.pdf", "kind": "publisher"}


class Web:
    """Fake websites: `pages` maps a URL to a response (or an exception to raise)."""

    def __init__(self, pages):
        self.pages = pages
        self.requests: list[httpx.Request] = []
        self.sleeps: list[float] = []
        self.now = 0.0

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer = self.pages.get(str(request.url), httpx.Response(404))
        if isinstance(answer, Exception):
            raise answer
        return answer

    def finder(self) -> FreePdfFinder:
        def sleep(seconds):
            self.sleeps.append(seconds)
            self.now += seconds

        return FreePdfFinder(
            httpx.Client(transport=httpx.MockTransport(self.handle)),
            clock=lambda: self.now,
            sleep=sleep,
        )

    @property
    def urls(self) -> list[str]:
        return [str(r.url) for r in self.requests]


def pdf_response(data: bytes) -> httpx.Response:
    return httpx.Response(200, content=data, headers={"Content-Type": "application/pdf"})


def test_tries_arxiv_then_repositories_then_publishers():
    assert candidates("1512.03385", [PUBLISHER, REPOSITORY]) == [
        "https://export.arxiv.org/pdf/1512.03385",
        REPOSITORY["url"],
        PUBLISHER["url"],
    ]


def test_arxiv_links_go_to_the_export_address_once():
    arxiv = {"url": "https://arxiv.org/pdf/1512.03385", "kind": "repository"}
    assert candidates("1512.03385", [arxiv]) == ["https://export.arxiv.org/pdf/1512.03385"]
    assert candidates(None, [arxiv]) == ["https://export.arxiv.org/pdf/1512.03385"]


def test_finds_the_pdf_and_says_who_we_are():
    data = paper_pdf()
    web = Web({REPOSITORY["url"]: pdf_response(data)})
    found = web.finder().find(TITLE, None, [REPOSITORY, PUBLISHER])
    assert found.url == REPOSITORY["url"] and found.data == data
    assert found.layout.file_hash == hashlib.sha256(data).hexdigest()
    assert web.urls == [REPOSITORY["url"]]  # stops at the first good copy
    assert web.requests[0].headers["user-agent"] == USER_AGENT


@pytest.mark.parametrize(
    "bad",
    [
        httpx.Response(200, text="<html>Please sign in</html>"),  # a web page, not a PDF
        httpx.Response(404),
        httpx.Response(200, content=b"%PDF-" + b"0" * MAX_BYTES),  # over 20 MB
        httpx.Response(200, content=b"%PDF-", headers={"Content-Length": str(MAX_BYTES + 1)}),
        pdf_response(paper_pdf("A Completely Different Paper About Gardening")),
    ],
    ids=["web-page", "missing", "too-big", "says-too-big", "another-paper"],
)
def test_skips_links_that_dont_give_this_papers_pdf(bad):
    good = paper_pdf()
    web = Web({REPOSITORY["url"]: bad, PUBLISHER["url"]: pdf_response(good)})
    found = web.finder().find(TITLE, None, [REPOSITORY, PUBLISHER])
    assert found.url == PUBLISHER["url"]


def test_a_title_written_a_little_differently_still_matches():
    data = paper_pdf("Deep Resid-\nual Learning for Image Recognition")
    web = Web({REPOSITORY["url"]: pdf_response(data)})
    assert web.finder().find(TITLE, None, [REPOSITORY]) is not None


def test_nothing_found_is_none():
    web = Web({})
    assert web.finder().find(TITLE, "1512.03385", [REPOSITORY]) is None
    assert len(web.urls) == 2


@pytest.mark.parametrize(
    "down",
    [httpx.Response(503), httpx.Response(429), httpx.ConnectTimeout("slow")],
    ids=["503", "429", "timeout"],
)
def test_a_site_that_is_down_means_try_later(down):
    web = Web({REPOSITORY["url"]: down})
    with pytest.raises(TryLater):
        web.finder().find(TITLE, None, [REPOSITORY])


def test_waits_between_requests_to_the_same_site():
    web = Web({})
    finder = web.finder()
    finder.find(TITLE, "1512.03385", [])
    finder.find(TITLE, "1706.03762", [])  # arXiv: 3 seconds apart
    finder.find(TITLE, None, [REPOSITORY])
    finder.find(TITLE, None, [REPOSITORY])  # other sites: 1 second apart
    assert web.sleeps == [3.0, 1.0]


# The worker with a finder, against the test database.


def test_a_paper_without_a_pdf_gets_its_free_copy(conn):  # noqa: F811
    data = paper_pdf()
    paper, _ = new_paper(conn)
    conn.execute(
        "update papers set title = %s, oa_locations = %s where id = %s",
        [TITLE, psycopg.types.json.Jsonb([REPOSITORY]), paper],
    )
    web = Web({REPOSITORY["url"]: pdf_response(data)})
    storage = FakeStorage()

    work_once(conn, storage, web.finder())

    assert paper_state(conn, paper) == ("ready", None)
    row = conn.execute(
        "select storage_path, source_url, origin, sha256, size_bytes from paper_files"
        " where paper_id = %s",
        [paper],
    ).fetchone()
    # The link and fingerprint are kept, not the file.
    assert row == (
        None,
        REPOSITORY["url"],
        "open_access",
        hashlib.sha256(data).hexdigest(),
        len(data),
    )
    assert storage.downloads == 0
    pages = conn.execute(
        "select page_count from paper_texts where sha256 = %s", [row[3]]
    ).fetchone()
    assert pages == (1,)


def test_no_free_copy_says_so(conn):  # noqa: F811
    paper, _ = new_paper(conn)
    work_once(conn, FakeStorage(), Web({}).finder())
    assert paper_state(conn, paper) == ("none", NO_FREE_PDF)
    assert jobs_waiting(conn) == 0


def test_a_site_that_is_down_is_tried_again(conn):  # noqa: F811
    paper, _ = new_paper(conn)
    conn.execute(
        "update papers set oa_locations = %s where id = %s",
        [psycopg.types.json.Jsonb([REPOSITORY]), paper],
    )
    work_once(conn, FakeStorage(), Web({REPOSITORY["url"]: httpx.Response(503)}).finder())
    assert paper_state(conn, paper) == ("queued", "A free copy's site answered 503.")
    assert jobs_waiting(conn) == 1


def test_an_upload_during_the_search_wins(conn):  # noqa: F811
    paper, _ = new_paper(conn)
    conn.execute("update papers set title = %s where id = %s", [TITLE, paper])
    uploaded = paper_pdf(body="My own copy")

    class UploadsMeanwhile:
        def find(self, *args):
            conn.execute(
                "insert into paper_files (paper_id, storage_path, sha256, size_bytes)"
                " values (%s, 'u/own.pdf', %s, 1)",
                [paper, hashlib.sha256(uploaded).hexdigest()],
            )
            return (
                Web({REPOSITORY["url"]: pdf_response(paper_pdf())})
                .finder()
                .find(TITLE, None, [REPOSITORY])
            )

    work_once(conn, FakeStorage(), UploadsMeanwhile())
    origin = conn.execute("select origin from paper_files where paper_id = %s", [paper]).fetchone()
    assert origin == ("upload",)
