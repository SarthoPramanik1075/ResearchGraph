"""One job from the queue: read one paper's PDF and store what it says. See docs/PLAN.md.

pgmq does the hard parts. pgmq.read takes a job with FOR UPDATE SKIP LOCKED, so two workers
never get the same one, and hides it for VISIBILITY seconds. If the worker stops (the Mac
sleeps, the network drops), the job reappears by itself and is taken again. read_ct counts
how often it was taken, which gives the retry limit.
"""

import hashlib
import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from psycopg import Connection
from psycopg.types.json import Jsonb

from .extracting import Later, extract_paper
from .free_pdfs import FreePdf, TryLater
from .llm import LLMClient
from .pdf_text import PARSER_VERSION, PaperLayout, PdfError, read_layout
from .storage import StorageError

QUEUE = "papers"
# Long enough for any PDF; short enough that a job lost to a sleeping Mac comes back soon.
VISIBILITY = 600
MAX_TRIES = 3
# Papers in these states are waiting for the worker. Any other state means the job is
# out of date: the PDF was removed, or the paper was already read or given up on.
ACTIVE = ("queued", "fetching", "reading", "extracting")

NO_PDF = "No PDF yet. Upload the PDF to read this paper."
NO_FREE_PDF = "No free PDF found. Upload the PDF to read this paper."
GAVE_UP = "Reading stopped 3 times without finishing. Press Retry to try again."
UNEXPECTED = "Something went wrong while reading this PDF. It will be tried again."
CHANGED = "The stored PDF doesn't match its fingerprint. Please upload it again."
DROPPED = "The worker lost its connection to the database (slow or unstable internet)."
# Connection drops don't use up one of the MAX_TRIES, but never loop forever either.
MAX_DROPS = 10

log = logging.getLogger(__name__)


class Downloads(Protocol):
    def download(self, path: str) -> bytes: ...


class Finds(Protocol):
    def find(
        self, title: str, arxiv_id: str | None, oa_locations: list[dict]
    ) -> FreePdf | None: ...


@dataclass(frozen=True)
class Job:
    msg_id: int
    read_ct: int
    message: dict


class LostDatabase(Exception):
    """The database went away while this job was in hand. The worker puts it back as soon
    as it has reconnected, instead of leaving it hidden for VISIBILITY seconds."""

    def __init__(self, job: Job):
        super().__init__(f"Lost the database during job {job.msg_id}")
        self.job = job


def take_job(db: Connection, visibility: int = VISIBILITY) -> Job | None:
    row = db.execute(
        "select msg_id, read_ct, message from pgmq.read(%s, %s, 1)", [QUEUE, visibility]
    ).fetchone()
    return Job(*row) if row else None


def retry_delay(tries: int) -> int:
    """Seconds before a failed try is taken again: 1, then 2, then 3 minutes."""
    return 60 * tries


def work_once(
    db: Connection,
    storage: Downloads,
    finder: Finds | None = None,
    visibility: int = VISIBILITY,
    delay: Callable[[int], int] = retry_delay,
    ai: LLMClient | None = None,
) -> bool:
    """Takes and handles one job. False when the queue had nothing for us. Without a
    finder, papers with no uploaded PDF aren't looked for online; without an AI client,
    papers are read but not extracted."""
    job = take_job(db, visibility)
    if job is None:
        return False
    try:
        try:
            handle(db, storage, finder, job, ai)
        except Later as later:
            wait_for_ai(db, job, later)
        except (PdfError, StorageError, TryLater) as error:
            _try_again_later(db, job, str(error), delay)
        except Exception:
            if db.closed or db.broken:
                raise
            # A bug. Log it in full; never hide it.
            log.exception("Job %s for %s failed", job.msg_id, job.message)
            _try_again_later(db, job, UNEXPECTED, delay)
    except Exception as error:
        # The connection died, for example during a long download on a slow network.
        if db.closed or db.broken:
            raise LostDatabase(job) from error
        raise
    return True


def put_back(db: Connection, job: Job) -> None:
    """After a reconnect: the job that was in hand when the database went away is taken
    again now. If it had already finished, nothing changes.

    On an unstable network the connection can drop every few minutes, which isn't the
    paper's fault, so the job is sent again as a new one: its tries start over. The
    message counts the drops, and after MAX_DROPS a drop counts as a try again."""
    paper_id = _paper_id(job.message)
    drops = int(job.message.get("drops", 0)) + 1
    if paper_id is None or drops > MAX_DROPS:
        _try_again_later(db, job, DROPPED, lambda tries: 0)
        return
    with db.transaction():
        deleted = db.execute("select pgmq.delete(%s, %s)", [QUEUE, job.msg_id]).fetchone()[0]
        if not deleted:
            return  # it had finished before the connection dropped
        db.execute(
            """update papers set status = 'queued', status_reason = %s, status_changed_at = now()
               where id = %s and status = any(%s)""",
            [DROPPED, paper_id, list(ACTIVE)],
        )
        db.execute("select pgmq.send(%s, %s)", [QUEUE, Jsonb({**job.message, "drops": drops})])
    log.warning("Job %s: %s Sent again (drop %d of %d).", job.msg_id, DROPPED, drops, MAX_DROPS)


def wait_for_ai(db: Connection, job: Job, later: Later) -> None:
    """The AI can't be asked now. The job is sent again with a delay, as a new job, so
    waiting doesn't use up its tries. The message counts the waits."""
    paper_id = _paper_id(job.message)
    with db.transaction():
        deleted = db.execute("select pgmq.delete(%s, %s)", [QUEUE, job.msg_id]).fetchone()[0]
        if not deleted or paper_id is None:
            return
        db.execute(
            """update papers set status = 'queued', status_reason = %s,
                                 status_changed_at = now(), extraction = 'waiting',
                                 extraction_reason = %s
               where id = %s and status = any(%s)""",
            [later.reason, later.reason, paper_id, list(ACTIVE)],
        )
        waits = int(job.message.get("waits", 0)) + 1
        db.execute(
            "select pgmq.send(%s, %s, %s)",
            [QUEUE, Jsonb({**job.message, "waits": waits}), later.seconds],
        )
    log.warning("Paper %s: %s Again in %d s.", paper_id, later.reason, later.seconds)


def handle(
    db: Connection, storage: Downloads, finder: Finds | None, job: Job, ai: LLMClient | None = None
) -> None:
    paper_id = _paper_id(job.message)
    if paper_id is None:
        log.error("Job %s has no valid paper_id: %s. Archived.", job.msg_id, job.message)
        _archive(db, job)
        return

    paper = db.execute(
        """select p.status, p.status_reason, f.sha256, f.storage_path, f.origin,
                  p.title, p.arxiv_id, p.oa_locations
           from papers p left join paper_files f on f.paper_id = p.id
           where p.id = %s""",
        [paper_id],
    ).fetchone()
    if paper is None or paper[0] not in ACTIVE:
        _delete(db, job)  # deleted, or the job is out of date
        return
    _status, last_reason, sha256, storage_path, origin, title, arxiv_id, oa_locations = paper

    if job.read_ct > MAX_TRIES:
        _set_status(db, paper_id, "failed", last_reason or GAVE_UP)
        _archive(db, job)
        log.warning("Paper %s failed after %d tries: %s", paper_id, MAX_TRIES, last_reason)
        return

    if origin == "open_access" and not _already_read(db, sha256):
        # A free copy we didn't keep, to be read again (say, after a reader upgrade).
        # Look for it again: the copy online may have changed.
        db.execute(
            "delete from paper_files where paper_id = %s and origin = 'open_access'", [paper_id]
        )
        sha256 = None

    if sha256 is None:
        if finder is None:
            _set_status(db, paper_id, "none", NO_PDF)
            _delete(db, job)
            return
        _set_status(db, paper_id, "fetching", None)
        log.info("Looking for a free PDF of paper %s (try %d)", paper_id, job.read_ct)
        found = finder.find(title, arxiv_id, oa_locations or [])
        if found is None:
            _set_status(db, paper_id, "none", NO_FREE_PDF)
            _delete(db, job)
            log.info("No free PDF found for paper %s", paper_id)
            return
        if not _save_free_copy(db, paper_id, found):
            # A PDF was uploaded meanwhile; its own job reads it.
            _delete(db, job)
            return
        sha256 = found.layout.file_hash
        _set_status(db, paper_id, "reading", None)
        if not _already_read(db, sha256):
            _store(db, found.layout)
        if ai is not None:
            extract_paper(db, ai, job.msg_id, job.message, paper_id, sha256)
        _finish(db, job, paper_id, sha256)
        return

    _set_status(db, paper_id, "reading", None)
    log.info("Reading paper %s (try %d)", paper_id, job.read_ct)
    if not _already_read(db, sha256):
        data = storage.download(storage_path)
        if hashlib.sha256(data).hexdigest() != sha256:
            _give_up(db, job, paper_id, CHANGED)
            return
        try:
            layout = read_layout(data)
        except PdfError as error:
            # The file itself is the problem: trying again would give the same answer.
            _give_up(db, job, paper_id, str(error))
            return
        _store(db, layout)
    if ai is not None:
        extract_paper(db, ai, job.msg_id, job.message, paper_id, sha256)
    _finish(db, job, paper_id, sha256)


def _save_free_copy(db: Connection, paper_id: UUID, found: FreePdf) -> bool:
    """Records the free copy as the paper's PDF: link and fingerprint, not the file."""
    return (
        db.execute(
            """insert into paper_files (paper_id, storage_path, source_url, origin, sha256,
                                        size_bytes)
               values (%s, null, %s, 'open_access', %s, %s)
               on conflict (paper_id) do nothing""",
            [paper_id, found.url, found.layout.file_hash, len(found.data)],
        ).rowcount
        == 1
    )


def _finish(db: Connection, job: Job, paper_id: UUID, sha256: str) -> None:
    with db.transaction():
        # Only if nobody changed the paper meanwhile (a new PDF, or the PDF removed).
        done = db.execute(
            """update papers set status = 'ready', status_reason = null,
                                 status_changed_at = now()
               where id = %s and status in ('reading', 'extracting')
                 and exists (select 1 from paper_files where paper_id = %s and sha256 = %s)""",
            [paper_id, paper_id, sha256],
        ).rowcount
        if done or not _still_active(db, paper_id):
            _delete(db, job)
            if done:
                log.info("Paper %s is ready.", paper_id)
            return
        # A new PDF arrived while we read the old one. Its upload didn't add a job, because
        # one (this one) was already waiting, so read again now.
        _set_status(db, paper_id, "queued", None)
        db.execute("select pgmq.set_vt(%s, %s, 0)", [QUEUE, job.msg_id])


def _store(db: Connection, layout: PaperLayout) -> None:
    db.execute(
        """insert into paper_texts (sha256, page_count, pages, lines, sections, parser_version)
           values (%s, %s, %s, %s, %s, %s)
           on conflict (sha256) do update
             set page_count = excluded.page_count, pages = excluded.pages,
                 lines = excluded.lines, sections = excluded.sections,
                 parser_version = excluded.parser_version, created_at = now()
             where paper_texts.parser_version <> excluded.parser_version""",
        [
            layout.file_hash,
            len(layout.pages),
            Jsonb([{"text": p.text, "width": p.width, "height": p.height} for p in layout.pages]),
            # Compact: [page, x0, y0, x1, y1, start, end] per line.
            Jsonb([[ln.page, ln.x0, ln.y0, ln.x1, ln.y1, ln.start, ln.end] for ln in layout.lines]),
            Jsonb(
                [
                    {"name": s.name, "level": s.level, "page": s.page, "y": s.y}
                    for s in layout.sections
                ]
            ),
            PARSER_VERSION,
        ],
    )


def _try_again_later(db: Connection, job: Job, reason: str, delay: Callable[[int], int]) -> None:
    paper_id = _paper_id(job.message)
    if paper_id is not None:
        db.execute(
            """update papers set status = 'queued', status_reason = %s, status_changed_at = now()
               where id = %s and status = any(%s)""",
            [reason, paper_id, list(ACTIVE)],
        )
    db.execute("select pgmq.set_vt(%s, %s, %s)", [QUEUE, job.msg_id, delay(job.read_ct)])
    log.warning("Job %s, try %d: %s", job.msg_id, job.read_ct, reason)


def _give_up(db: Connection, job: Job, paper_id: UUID, reason: str) -> None:
    _set_status(db, paper_id, "failed", reason)
    _archive(db, job)
    log.warning("Paper %s failed: %s", paper_id, reason)


def _already_read(db: Connection, sha256: str) -> bool:
    """The same file, for any paper or user, is read once (and re-read after a parser
    upgrade)."""
    return (
        db.execute(
            "select 1 from paper_texts where sha256 = %s and parser_version = %s",
            [sha256, PARSER_VERSION],
        ).fetchone()
        is not None
    )


def _still_active(db: Connection, paper_id: UUID) -> bool:
    row = db.execute("select status from papers where id = %s", [paper_id]).fetchone()
    return row is not None and row[0] in ACTIVE


def _set_status(db: Connection, paper_id: UUID, status: str, reason: str | None) -> None:
    db.execute(
        """update papers set status = %s, status_reason = %s, status_changed_at = now()
           where id = %s""",
        [status, reason, paper_id],
    )


def _delete(db: Connection, job: Job) -> None:
    db.execute("select pgmq.delete(%s, %s::bigint)", [QUEUE, job.msg_id])


def _archive(db: Connection, job: Job) -> None:
    """Kept in pgmq.a_papers, so a failed job can be looked at later."""
    db.execute("select pgmq.archive(%s, %s::bigint)", [QUEUE, job.msg_id])


def _paper_id(message: dict) -> UUID | None:
    try:
        return UUID(str(message["paper_id"]))
    except (KeyError, TypeError, ValueError):
        return None
