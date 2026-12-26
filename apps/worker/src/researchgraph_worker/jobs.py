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

from .pdf_text import PARSER_VERSION, PaperLayout, PdfError, read_layout
from .storage import StorageError

QUEUE = "papers"
# Long enough for any PDF; short enough that a job lost to a sleeping Mac comes back soon.
VISIBILITY = 600
MAX_TRIES = 3
# Papers in these states are waiting for the worker. Any other state means the job is
# out of date: the PDF was removed, or the paper was already read or given up on.
ACTIVE = ("queued", "fetching", "reading")

NO_PDF = "No PDF yet. Upload the PDF to read this paper."
GAVE_UP = "Reading stopped 3 times without finishing. Press Retry to try again."
UNEXPECTED = "Something went wrong while reading this PDF. It will be tried again."
CHANGED = "The stored PDF doesn't match its fingerprint. Please upload it again."

log = logging.getLogger(__name__)


class Downloads(Protocol):
    def download(self, path: str) -> bytes: ...


@dataclass(frozen=True)
class Job:
    msg_id: int
    read_ct: int
    message: dict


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
    visibility: int = VISIBILITY,
    delay: Callable[[int], int] = retry_delay,
) -> bool:
    """Takes and handles one job. False when the queue had nothing for us."""
    job = take_job(db, visibility)
    if job is None:
        return False
    try:
        handle(db, storage, job)
    except (PdfError, StorageError) as error:
        _try_again_later(db, job, str(error), delay)
    except Exception:
        # A bug, or the database went away. Log it in full; never hide it. If the database
        # is gone, the job comes back by itself after VISIBILITY seconds.
        log.exception("Job %s for %s failed", job.msg_id, job.message)
        if db.closed or db.broken:
            raise
        _try_again_later(db, job, UNEXPECTED, delay)
    return True


def handle(db: Connection, storage: Downloads, job: Job) -> None:
    paper_id = _paper_id(job.message)
    if paper_id is None:
        log.error("Job %s has no valid paper_id: %s. Archived.", job.msg_id, job.message)
        _archive(db, job)
        return

    paper = db.execute(
        """select p.status, p.status_reason, f.sha256, f.storage_path
           from papers p left join paper_files f on f.paper_id = p.id
           where p.id = %s""",
        [paper_id],
    ).fetchone()
    if paper is None or paper[0] not in ACTIVE:
        _delete(db, job)  # deleted, or the job is out of date
        return
    _status, last_reason, sha256, storage_path = paper

    if job.read_ct > MAX_TRIES:
        _set_status(db, paper_id, "failed", last_reason or GAVE_UP)
        _archive(db, job)
        log.warning("Paper %s failed after %d tries: %s", paper_id, MAX_TRIES, last_reason)
        return
    if sha256 is None:
        # Task 4 looks for a free copy online here instead.
        _set_status(db, paper_id, "none", NO_PDF)
        _delete(db, job)
        return

    _set_status(db, paper_id, "reading", None)
    log.info("Reading paper %s (try %d)", paper_id, job.read_ct)
    if not _already_read(db, sha256):
        if storage_path is None:
            raise StorageError("This PDF isn't stored here.")  # free copies come in Task 4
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
    _finish(db, job, paper_id, sha256)


def _finish(db: Connection, job: Job, paper_id: UUID, sha256: str) -> None:
    with db.transaction():
        # Only if nobody changed the paper meanwhile (a new PDF, or the PDF removed).
        done = db.execute(
            """update papers set status = 'ready', status_reason = null,
                                 status_changed_at = now()
               where id = %s and status = 'reading'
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
        """insert into paper_texts (sha256, page_count, pages, lines, parser_version)
           values (%s, %s, %s, %s, %s)
           on conflict (sha256) do nothing""",
        [
            layout.file_hash,
            len(layout.pages),
            Jsonb([{"text": p.text, "width": p.width, "height": p.height} for p in layout.pages]),
            # Compact: [page, x0, y0, x1, y1, start, end] per line.
            Jsonb([[ln.page, ln.x0, ln.y0, ln.x1, ln.y1, ln.start, ln.end] for ln in layout.lines]),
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
