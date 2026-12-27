"""The worker against the real local test database (scripts/test-db.sh)."""

import hashlib
import threading
import time
from uuid import uuid4

import httpx
import psycopg
import pymupdf
import pytest
from researchgraph_worker import jobs
from researchgraph_worker.jobs import GAVE_UP, NO_PDF, take_job, work_once
from researchgraph_worker.pdf_text import PARSER_VERSION
from researchgraph_worker.storage import Storage, StorageError
from researchgraph_worker.worker import APPLICATION_NAME, run


def make_pdf(*pages: str, **save_options) -> bytes:
    with pymupdf.open() as document:
        for text in pages:
            document.new_page().insert_text((72, 72), text)
        return document.tobytes(**save_options)


class FakeStorage:
    def __init__(self, files=None, error: Exception | None = None):
        self.files = dict(files or {})
        self.error = error
        self.downloads = 0

    def download(self, path: str) -> bytes:
        self.downloads += 1
        if self.error:
            raise self.error
        return self.files[path]


@pytest.fixture
def conn(database_url):
    """Like the worker's connection, with an empty queue."""
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute("select pgmq.purge_queue('papers')")
        yield connection
        connection.execute("select pgmq.purge_queue('papers')")


def new_paper(conn, pdf: bytes | None = None, status: str = "queued") -> tuple[str, str | None]:
    """A paper in its own project, queued with one job like the API does it."""
    user = uuid4()
    conn.execute("insert into auth.users (id) values (%s)", [user])
    project = conn.execute(
        "insert into projects (owner_id, name) values (%s, 'p') returning id", [user]
    ).fetchone()[0]
    paper = conn.execute(
        "insert into papers (project_id, title, source, status) values (%s, 't', 'pdf', %s)"
        " returning id",
        [project, status],
    ).fetchone()[0]
    path = None
    if pdf is not None:
        path = f"{user}/{uuid4()}.pdf"
        conn.execute(
            "insert into paper_files (paper_id, storage_path, sha256, size_bytes)"
            " values (%s, %s, %s, %s)",
            [paper, path, hashlib.sha256(pdf).hexdigest(), len(pdf)],
        )
    conn.execute("select pgmq.send('papers', jsonb_build_object('paper_id', %s::text))", [paper])
    return str(paper), path


def paper_state(conn, paper_id):
    return conn.execute(
        "select status, status_reason from papers where id = %s", [paper_id]
    ).fetchone()


def jobs_waiting(conn) -> int:
    return conn.execute("select count(*) from pgmq.q_papers").fetchone()[0]


def jobs_archived(conn, paper_id) -> int:
    return conn.execute(
        "select count(*) from pgmq.a_papers where message->>'paper_id' = %s", [paper_id]
    ).fetchone()[0]


NO_DELAY = {"delay": lambda tries: 0}


def test_reads_an_uploaded_pdf_and_stores_pages_and_lines(conn):
    pdf = make_pdf("First page text", "Second page text")
    paper, path = new_paper(conn, pdf)
    storage = FakeStorage({path: pdf})

    assert work_once(conn, storage) is True
    assert paper_state(conn, paper) == ("ready", None)
    assert jobs_waiting(conn) == 0
    page_count, pages, lines, version = conn.execute(
        "select page_count, pages, lines, parser_version from paper_texts where sha256 = %s",
        [hashlib.sha256(pdf).hexdigest()],
    ).fetchone()
    assert page_count == 2 and version == PARSER_VERSION
    assert pages[0]["text"] == "First page text\n"
    assert (pages[0]["width"], pages[0]["height"]) == (595.0, 842.0)
    number, x0, y0, x1, y1, start, end = lines[1]
    assert number == 2 and pages[1]["text"][start:end] == "Second page text"
    assert 70 < x0 < x1 and y0 < 72 < y1
    # Nothing left to do.
    assert work_once(conn, storage) is False


def test_the_same_file_is_read_only_once(conn):
    pdf = make_pdf(f"Shared {uuid4()}")
    first, path = new_paper(conn, pdf)
    storage = FakeStorage({path: pdf})
    work_once(conn, storage)
    second, _ = new_paper(conn, pdf)
    work_once(conn, storage)
    assert paper_state(conn, second) == ("ready", None)
    assert storage.downloads == 1


def test_two_workers_never_get_the_same_job(conn, database_url):
    new_paper(conn, make_pdf("x"))
    with psycopg.connect(database_url, autocommit=True) as other:
        assert take_job(conn) is not None
        assert take_job(other) is None


def test_a_job_comes_back_when_the_worker_stops_mid_job(conn):
    pdf = make_pdf(f"Comes back {uuid4()}")
    paper, path = new_paper(conn, pdf)
    taken = take_job(conn, visibility=1)  # then the "Mac sleeps": nothing is finished
    assert take_job(conn) is None
    time.sleep(1.5)
    assert work_once(conn, FakeStorage({path: pdf})) is True
    assert paper_state(conn, paper) == ("ready", None)
    assert taken.read_ct == 1


def test_gives_up_after_three_tries_with_the_last_reason(conn):
    paper, _ = new_paper(conn, make_pdf("x"))
    storage = FakeStorage(error=StorageError("File storage answered 503."))
    for _ in range(3):
        work_once(conn, storage, **NO_DELAY)
        assert paper_state(conn, paper) == ("queued", "File storage answered 503.")
    work_once(conn, storage, **NO_DELAY)
    assert paper_state(conn, paper) == ("failed", "File storage answered 503.")
    assert storage.downloads == 3
    assert jobs_waiting(conn) == 0 and jobs_archived(conn, paper) == 1


def test_three_lost_tries_without_a_reason_say_so(conn):
    paper, _ = new_paper(conn, make_pdf("x"))
    for _ in range(3):
        take_job(conn, visibility=0)
    work_once(conn, FakeStorage())
    assert paper_state(conn, paper) == ("failed", GAVE_UP)


def test_a_failed_try_waits_before_the_next(conn):
    paper, _ = new_paper(conn, make_pdf("x"))
    work_once(conn, FakeStorage(error=StorageError("down")))  # waits 60 s by default
    assert take_job(conn) is None


@pytest.mark.parametrize(
    ("pdf", "reason"),
    [
        (make_pdf(""), "This PDF has no text. It may be a scan, which is not supported."),
        (
            make_pdf("secret", encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="pw", owner_pw="pw"),
            "This PDF is protected by a password.",
        ),
    ],
    ids=["scan", "password"],
)
def test_unreadable_pdfs_fail_at_once_with_the_reason(conn, pdf, reason):
    paper, path = new_paper(conn, pdf)
    storage = FakeStorage({path: pdf})
    work_once(conn, storage)
    assert paper_state(conn, paper) == ("failed", reason)
    assert jobs_waiting(conn) == 0 and jobs_archived(conn, paper) == 1
    assert storage.downloads == 1  # not tried again


def test_a_file_that_doesnt_match_its_fingerprint_fails(conn):
    paper, path = new_paper(conn, make_pdf("original"))
    work_once(conn, FakeStorage({path: make_pdf("something else")}))
    assert paper_state(conn, paper) == ("failed", jobs.CHANGED)


def test_a_paper_without_a_pdf_says_so(conn):
    paper, _ = new_paper(conn)
    work_once(conn, FakeStorage())
    assert paper_state(conn, paper) == ("none", NO_PDF)
    assert jobs_waiting(conn) == 0


@pytest.mark.parametrize("status", ["none", "ready", "failed"])
def test_out_of_date_jobs_are_dropped(conn, status):
    paper, _ = new_paper(conn, make_pdf("x"), status=status)
    storage = FakeStorage()
    assert work_once(conn, storage) is True
    assert paper_state(conn, paper)[0] == status
    assert storage.downloads == 0 and jobs_waiting(conn) == 0


def test_a_job_for_a_deleted_paper_is_dropped(conn):
    paper, _ = new_paper(conn, make_pdf("x"))
    conn.execute("delete from papers where id = %s", [paper])
    assert work_once(conn, FakeStorage()) is True
    assert jobs_waiting(conn) == 0


def test_a_new_pdf_during_reading_is_read_next(conn):
    old, new = make_pdf(f"Old {uuid4()}"), make_pdf(f"New {uuid4()}")
    paper, path = new_paper(conn, old)

    class SwapsThePdf(FakeStorage):
        def download(self, p):
            # The user uploads a new PDF while the worker reads the old one. The paper is
            # already queued by our job, so the API adds no second job.
            conn.execute(
                "update paper_files set sha256 = %s where paper_id = %s",
                [hashlib.sha256(new).hexdigest(), paper],
            )
            conn.execute("update papers set status = 'queued' where id = %s", [paper])
            self.files[p] = new
            return old

    work_once(conn, SwapsThePdf())
    assert paper_state(conn, paper) == ("queued", None)
    assert jobs_waiting(conn) == 1
    work_once(conn, FakeStorage({path: new}))
    assert paper_state(conn, paper) == ("ready", None)


def test_storage_download(conn):
    seen = []

    def reply(request):
        seen.append(request)
        return httpx.Response(200, content=b"%PDF-1.7")

    storage = Storage(
        "https://x.supabase.co/", "secret", httpx.Client(transport=httpx.MockTransport(reply))
    )
    assert storage.download("user/a b.pdf") == b"%PDF-1.7"
    assert str(seen[0].url) == "https://x.supabase.co/storage/v1/object/papers/user/a%20b.pdf"
    assert seen[0].headers["authorization"] == "Bearer secret"

    for answer in (httpx.Response(404), httpx.Response(500)):
        broken = httpx.Client(transport=httpx.MockTransport(lambda r, a=answer: a))
        with pytest.raises(StorageError):
            Storage("https://x.supabase.co", "secret", broken).download("p.pdf")


def test_the_loop_beats_reconnects_and_keeps_working(conn, database_url):
    conn.execute("delete from worker_heartbeat")
    stop = threading.Event()
    storage = FakeStorage()
    thread = threading.Thread(
        target=run,
        args=(database_url, storage, None, stop),
        kwargs={"poll": 0.1, "heartbeat": 0.2, "reconnect_first": 0.2},
        daemon=True,
    )
    thread.start()
    try:
        wait_until(lambda: conn.execute("select count(*) from worker_heartbeat").fetchone()[0])

        # The database drops the worker's connection, as after a sleep or a network drop.
        dropped = conn.execute(
            "select pg_terminate_backend(pid) from pg_stat_activity where application_name = %s",
            [APPLICATION_NAME],
        ).fetchall()
        assert dropped == [(True,)]
        pdf = make_pdf(f"After the drop {uuid4()}")
        paper, path = new_paper(conn, pdf)
        storage.files[path] = pdf
        wait_until(lambda: paper_state(conn, paper)[0] == "ready")
    finally:
        stop.set()
        thread.join(timeout=5)
    assert not thread.is_alive()


def wait_until(condition, seconds: float = 10) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return
        time.sleep(0.05)
    raise AssertionError("waited too long")


class DropsTheDatabaseOnce(FakeStorage):
    """Like a long download on a slow network, during which the database connection dies."""

    def __init__(self, files, conn):
        super().__init__(files)
        self.conn = conn

    def download(self, path: str) -> bytes:
        if self.downloads == 0:
            self.conn.execute(
                "select pg_terminate_backend(pid) from pg_stat_activity"
                " where application_name = %s",
                [APPLICATION_NAME],
            )
        return super().download(path)


def test_a_job_interrupted_by_a_lost_database_is_put_back_at_once(conn, database_url):
    pdf = make_pdf(f"Interrupted {uuid4()}")
    paper, path = new_paper(conn, pdf)
    storage = DropsTheDatabaseOnce({path: pdf}, conn)
    stop = threading.Event()
    thread = threading.Thread(
        target=run,
        args=(database_url, storage, None, stop),
        kwargs={"poll": 0.1, "heartbeat": 0.2, "reconnect_first": 0.2},
        daemon=True,
    )
    thread.start()
    try:
        # Without putting it back, it would stay hidden for 10 minutes (VISIBILITY).
        wait_until(lambda: paper_state(conn, paper)[0] == "ready")
    finally:
        stop.set()
        thread.join(timeout=5)
    assert storage.downloads == 2
    assert jobs_waiting(conn) == 0


def test_a_dropped_connection_does_not_use_up_a_try(conn):
    paper, _ = new_paper(conn, make_pdf("x"))
    for _ in range(5):
        jobs.put_back(conn, take_job(conn))
    job = take_job(conn)
    assert job.read_ct == 1 and job.message["drops"] == 5
    assert paper_state(conn, paper) == ("queued", jobs.DROPPED)


def test_after_too_many_drops_a_drop_counts_as_a_try(conn):
    paper, _ = new_paper(conn, make_pdf("x"))
    for _ in range(jobs.MAX_DROPS):
        jobs.put_back(conn, take_job(conn))
    jobs.put_back(conn, take_job(conn))
    assert take_job(conn).read_ct == 2


def test_a_job_that_finished_before_the_drop_is_not_sent_again(conn):
    pdf = make_pdf(f"Finished {uuid4()}")
    _, path = new_paper(conn, pdf)
    job = take_job(conn, visibility=0)
    work_once(conn, FakeStorage({path: pdf}))  # takes the same job again and finishes it
    jobs.put_back(conn, job)
    assert jobs_waiting(conn) == 0
