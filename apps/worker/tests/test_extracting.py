"""The AI step of a job, against the real local test database, with a fake AI client."""

import hashlib
from uuid import uuid4

import psycopg
import pymupdf
import pytest
from researchgraph_schema import PaperExtraction
from researchgraph_worker import extracting
from researchgraph_worker.extracting import BUSY, DAILY_LIMIT, MAX_WAITS, MISMATCH, item_row
from researchgraph_worker.jobs import work_once
from researchgraph_worker.llm import LLMError, LLMResult, LLMUnavailableError, Usage

TITLE = "Widget Networks for Testing"
PAGE_1 = (
    f"{TITLE}\n"
    "We propose WidgetNet for sorting small widgets.\n"
    "We train it on the WidgetBench collection of images."
)
PAGE_2 = "Table 1: Results\nWidgetNet 91.2\nTinyWidget 88.0\nAccuracy"


def item(value, quote, page=1):
    return {"value": value, "quote": quote, "page": page, "section": None}


ANSWER = {
    "research_problem": [],
    "method": [item("A widget network.", "We propose WidgetNet for sorting small widgets.")],
    # In a sentence; only in a table; invented.
    "models": [
        item("WidgetNet", "We propose WidgetNet for sorting small widgets."),
        item("TinyWidget", "TinyWidget is a smaller baseline model", page=2),
        item("GhostNet", "We also compare with GhostNet on all tasks"),
    ],
    "datasets": [item("WidgetBench", "We train it on the WidgetBench collection of images.")],
    "metrics": [],
    "findings": [],
    "limitations": [],
    "future_work": [],
}


class FakeAI:
    settings = {"model": "fake-model", "thinking": "low"}

    def __init__(self, error: Exception | None = None):
        self.error = error
        self.calls = 0

    def ask(self, system, text, schema):
        self.calls += 1
        if self.error:
            raise self.error
        return LLMResult(PaperExtraction.model_validate(ANSWER), Usage(1000, 200))

    def count_tokens(self, system, text, schema):
        return 1000


class FakeStorage:
    def __init__(self, files):
        self.files = files

    def download(self, path):
        return self.files[path]


def make_pdf(*pages: str) -> bytes:
    with pymupdf.open() as document:
        for text in pages:
            document.new_page().insert_text((72, 72), text)
        return document.tobytes()


PDF = make_pdf(PAGE_1, PAGE_2)


@pytest.fixture
def conn(database_url):
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute("select pgmq.purge_queue('papers')")
        yield connection
        connection.execute("select pgmq.purge_queue('papers')")


def new_paper(conn, arxiv_id="2501.00001", title=TITLE, pdf=PDF, confirmed=False, user=None):
    """An uploaded PDF for a paper in its own project, queued like the API does it."""
    if user is None:
        user = uuid4()
        conn.execute("insert into auth.users (id) values (%s)", [user])
    project = conn.execute(
        "insert into projects (owner_id, name) values (%s, 'p') returning id", [user]
    ).fetchone()[0]
    paper = conn.execute(
        """insert into papers (project_id, title, source, status, arxiv_id, pdf_confirmed)
           values (%s, %s, 'id', 'queued', %s, %s) returning id""",
        [project, title, arxiv_id, confirmed],
    ).fetchone()[0]
    path = f"{user}/{uuid4()}.pdf"
    conn.execute(
        "insert into paper_files (paper_id, storage_path, sha256, size_bytes)"
        " values (%s, %s, %s, %s)",
        [paper, path, hashlib.sha256(pdf).hexdigest(), len(pdf)],
    )
    conn.execute("select pgmq.send('papers', jsonb_build_object('paper_id', %s::text))", [paper])
    return paper, path, user


def run_job(conn, path, ai, pdf=PDF):
    assert work_once(conn, FakeStorage({path: pdf}), None, ai=ai)


def state(conn, paper):
    return conn.execute(
        "select status, extraction, extraction_reason from papers where id = %s", [paper]
    ).fetchone()


def items(conn, paper):
    return conn.execute(
        """select field, value, evidence, page, quote, quote_start, quote_end, origin, hidden
           from extracted_items where paper_id = %s order by field, position""",
        [paper],
    ).fetchall()


def papers_used(conn, user) -> int:
    row = conn.execute("select papers from llm_usage where user_id = %s", [user]).fetchone()
    return row[0] if row else 0


@pytest.fixture(autouse=True)
def generous_limits(monkeypatch):
    monkeypatch.setenv("EXTRACTIONS_PER_MONTH", "100")
    monkeypatch.setenv("AI_CALLS_PER_DAY", "100000")
    # Each test uses its own fake model, so the cache of one test doesn't serve another.
    FakeAI.settings = {"model": f"fake-{uuid4()}", "thinking": "low"}


def test_public_paper_is_extracted_and_every_quote_checked(conn):
    paper, path, user = new_paper(conn)
    ai = FakeAI()
    run_job(conn, path, ai)

    assert ai.calls == 1
    assert state(conn, paper) == ("ready", "done", None)
    rows = {(r[0], r[1]): r for r in items(conn, paper)}
    widget = rows[("models", "WidgetNet")]
    assert widget[2:4] == ("verified", 1)
    page_1 = conn.execute(
        "select pages->0->>'text' from paper_texts where sha256 = %s",
        [hashlib.sha256(PDF).hexdigest()],
    ).fetchone()[0]
    assert page_1[widget[5] : widget[6]] == "We propose WidgetNet for sorting small widgets."
    # The quote isn't on page 2, but the name is (in the table): the name is the evidence.
    tiny = rows[("models", "TinyWidget")]
    assert tiny[2:5] == ("found_in_table", 2, "TinyWidget")
    # Invented: kept, but marked.
    ghost = rows[("models", "GhostNet")]
    assert ghost[2] == "unverified" and ghost[5] is None
    assert papers_used(conn, user) == 1


def test_private_paper_is_never_sent(conn):
    paper, path, _ = new_paper(conn, arxiv_id=None)
    ai = FakeAI()
    run_job(conn, path, ai)
    assert ai.calls == 0
    assert state(conn, paper)[:2] == ("ready", "private")


def test_a_pdf_without_the_papers_title_waits_for_the_user(conn):
    paper, path, _ = new_paper(conn, title="Something Else Entirely About Gardens")
    ai = FakeAI()
    run_job(conn, path, ai)
    assert ai.calls == 0
    assert state(conn, paper) == ("ready", "mismatch", MISMATCH)

    confirmed, path, _ = new_paper(
        conn, title="Something Else Entirely About Gardens", confirmed=True
    )
    run_job(conn, path, ai)
    assert state(conn, confirmed)[1] == "done"


def test_the_same_file_is_sent_once_and_the_copy_is_free(conn):
    ai = FakeAI()
    first, path, _ = new_paper(conn)
    run_job(conn, path, ai)
    second, path, user = new_paper(conn)
    run_job(conn, path, ai)
    assert ai.calls == 1
    assert state(conn, second)[1] == "done"
    assert len(items(conn, second)) == len(items(conn, first))
    assert papers_used(conn, user) == 0


def test_monthly_limit(conn, monkeypatch):
    monkeypatch.setenv("EXTRACTIONS_PER_MONTH", "0")
    paper, path, _ = new_paper(conn)
    ai = FakeAI()
    run_job(conn, path, ai)
    assert ai.calls == 0
    assert state(conn, paper)[:2] == ("ready", "over_quota")


def waiting_job(conn):
    return conn.execute(
        "select message, vt > now() + interval '30 seconds' from pgmq.q_papers"
    ).fetchall()


def test_daily_limit_waits_without_using_a_try(conn, monkeypatch):
    monkeypatch.setenv("AI_CALLS_PER_DAY", "0")
    paper, path, _ = new_paper(conn)
    ai = FakeAI()
    run_job(conn, path, ai)
    assert ai.calls == 0
    assert state(conn, paper) == ("queued", "waiting", DAILY_LIMIT)
    [(message, later)] = waiting_job(conn)
    assert message["waits"] == 1 and later


def test_busy_service_is_tried_later_and_not_counted(conn):
    paper, path, _ = new_paper(conn)
    ai = FakeAI(LLMUnavailableError("503 overloaded"))
    run_job(conn, path, ai)
    assert state(conn, paper) == ("queued", "waiting", BUSY)
    [(message, later)] = waiting_job(conn)
    assert later
    count = conn.execute(
        "select count(*) from extractions where model like %s", [f"%{FakeAI.settings['model']}%"]
    ).fetchone()[0]
    assert count == 0


def test_after_many_waits_extraction_stops_but_the_paper_is_readable(conn):
    paper, path, _ = new_paper(conn)
    conn.execute("select pgmq.purge_queue('papers')")
    conn.execute(
        "select pgmq.send('papers', jsonb_build_object('paper_id', %s::text, 'waits', %s))",
        [paper, MAX_WAITS],
    )
    run_job(conn, path, FakeAI(LLMUnavailableError("503 overloaded")))
    assert state(conn, paper) == ("ready", "failed", extracting.GAVE_UP_WAITING)


def test_unusable_answer_fails_and_is_recorded(conn):
    paper, path, user = new_paper(conn)
    run_job(conn, path, FakeAI(LLMError("stopped early: MAX_TOKENS", Usage(900, 50))))
    status, extraction, reason = state(conn, paper)
    assert (status, extraction) == ("ready", "failed")
    assert "MAX_TOKENS" in reason
    error = conn.execute(
        "select error, input_tokens from extractions where model like %s",
        [f"%{FakeAI.settings['model']}%"],
    ).fetchone()
    assert error == ("stopped early: MAX_TOKENS", 900)
    assert papers_used(conn, user) == 0


def test_corrections_survive_reprocessing(conn):
    paper, path, _ = new_paper(conn)
    ai = FakeAI()
    run_job(conn, path, ai)
    # What the API does: edit WidgetNet, remove GhostNet.
    conn.execute(
        """update extracted_items set ai_value = value, value = 'WidgetNet-L', origin = 'user'
           where paper_id = %s and value = 'WidgetNet'""",
        [paper],
    )
    conn.execute(
        "update extracted_items set hidden = true where paper_id = %s and value = 'GhostNet'",
        [paper],
    )
    conn.execute("update papers set status = 'queued' where id = %s", [paper])
    conn.execute("select pgmq.send('papers', jsonb_build_object('paper_id', %s::text))", [paper])
    run_job(conn, path, ai)

    models = [(r[1], r[7], r[8]) for r in items(conn, paper) if r[0] == "models"]
    assert sorted(models) == [
        ("GhostNet", "ai", True),
        ("TinyWidget", "ai", False),
        ("WidgetNet-L", "user", False),
    ]
    assert ai.calls == 1  # the second run used the stored answer


def test_names_need_two_letters_to_count_as_found():
    checked = PaperExtraction.model_validate(ANSWER)
    from researchgraph_schema.quotes import check_item

    short = check_item(checked.models[0].model_copy(update={"value": "W", "quote": "x"}), [PAGE_1])
    assert item_row("models", short, [PAGE_1])["evidence"] == "unverified"
