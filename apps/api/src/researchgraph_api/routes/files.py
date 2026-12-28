"""PDF upload, download links and removal.

The browser sends the PDF straight here, as the request body, because the website's
host (Vercel) refuses requests over 4.5 MB. Everything is checked before it is stored.
"""

import hashlib
from collections.abc import Callable
from urllib.parse import unquote
from uuid import UUID

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from psycopg import Connection
from pydantic import BaseModel
from researchgraph_schema.limits import papers_per_month
from starlette.concurrency import run_in_threadpool

from researchgraph_api.db import transaction
from researchgraph_api.deps import CurrentUser, Database
from researchgraph_api.openalex import OpenAlex, OpenAlexError
from researchgraph_api.pdfs import (
    ALLOWANCE_BYTES,
    MAX_PDF_BYTES,
    PdfError,
    PdfInfo,
    inspect_pdf,
    title_from_file_name,
    title_in_text,
)
from researchgraph_api.processing import queue_paper
from researchgraph_api.routes.papers import (
    COLUMNS,
    Paper,
    check_owner,
    insert_paper,
    owned_paper,
    touch,
)
from researchgraph_api.storage import LINK_SECONDS, Storage, delete_unused_files

router = APIRouter(tags=["files"])
# The worker reads free copies up to this size (free_pdfs.MAX_BYTES).
MAX_FREE_COPY_BYTES = 20 * 1024 * 1024


class Usage(BaseModel):
    pdf_bytes_used: int
    pdf_bytes_allowed: int
    # Papers extracted by the AI this calendar month, and the monthly limit.
    papers_extracted: int
    papers_allowed: int


class PdfLink(BaseModel):
    url: str
    expires_in: int


class PdfAdded(BaseModel):
    # added: a new paper. attached: the paper was already in the project, without a PDF.
    result: str
    # True when OpenAlex's record was confirmed by the PDF's own text.
    matched: bool
    paper: Paper


async def _read_pdf(request: Request) -> tuple[bytes, str]:
    """The request body, refused as soon as it passes 20 MB."""
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > MAX_PDF_BYTES:
        raise PdfError(413, "This PDF is over 20 MB.")
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_PDF_BYTES:
            raise PdfError(413, "This PDF is over 20 MB.")
    if not data:
        raise PdfError(422, "The file is empty.")
    # The browser sends the name URL-encoded, because headers can't hold every character.
    name = unquote(request.headers.get("x-file-name", "")).strip() or "paper.pdf"
    return bytes(data), name[:300]


def usage(db: Connection, user_id: UUID) -> int:
    """Bytes of PDFs this user stores. A file used by several papers counts once."""
    row = db.execute(
        """select coalesce(sum(size_bytes), 0) as used from (
             select distinct f.storage_path, f.size_bytes
             from paper_files f
             join papers p on p.id = f.paper_id
             join projects pr on pr.id = p.project_id
             where pr.owner_id = %s and f.storage_path is not null) files""",
        [user_id],
    ).fetchone()
    return int(row["used"])


def _mb(size: int) -> str:
    return f"{size / 1024 / 1024:.1f} MB"


def _store(db: Connection, storage: Storage, user_id: UUID, paper_id: UUID, data: bytes) -> None:
    """Saves the PDF for this paper, replacing any earlier one."""
    # One upload at a time per user, so two at once can't both fit the last free space.
    db.execute("select pg_advisory_xact_lock(hashtextextended(%s, 0))", [str(user_id)])
    sha256 = hashlib.sha256(data).hexdigest()
    path = f"{user_id}/{sha256}.pdf"
    stored = db.execute(
        """select 1 from paper_files f join papers p on p.id = f.paper_id
           join projects pr on pr.id = p.project_id
           where pr.owner_id = %s and f.storage_path = %s limit 1""",
        [user_id, path],
    ).fetchone()
    old = db.execute(
        "select storage_path, size_bytes, sha256 from paper_files where paper_id = %s",
        [paper_id],
    ).fetchone()
    if not stored:
        used = usage(db, user_id)
        # Replacing a file this paper alone uses frees its space.
        if old and not _shared(db, old["storage_path"], paper_id):
            used -= old["size_bytes"]
        if used + len(data) > ALLOWANCE_BYTES:
            left = max(ALLOWANCE_BYTES - used, 0)
            raise HTTPException(
                409,
                f"This PDF ({_mb(len(data))}) doesn't fit in your 50 MB: {_mb(left)} is left. "
                "Remove PDFs you no longer need.",
            )
        storage.upload(path, data)
    db.execute(
        """insert into paper_files (paper_id, storage_path, sha256, size_bytes, origin)
           values (%s, %s, %s, %s, 'upload')
           on conflict (paper_id) do update set storage_path = excluded.storage_path,
             sha256 = excluded.sha256, size_bytes = excluded.size_bytes, origin = 'upload',
             source_url = null, created_at = now()""",
        [paper_id, path, sha256, len(data)],
    )
    if old and old["storage_path"] != path:
        delete_unused_files(db, storage, [old["storage_path"]])
    if not old or old["sha256"] != sha256:
        # A different file: the user's "yes, this PDF is this paper" was about the old one.
        db.execute("update papers set pdf_confirmed = false where id = %s", [paper_id])
    # A new or different PDF: read it (again).
    queue_paper(db, paper_id)


def _shared(db: Connection, path: str, paper_id: UUID) -> bool:
    row = db.execute(
        "select 1 from paper_files where storage_path = %s and paper_id <> %s limit 1",
        [path, paper_id],
    ).fetchone()
    return row is not None


def _get_paper(db: Connection, paper_id: UUID) -> Paper:
    row = db.execute(f"select {COLUMNS} from papers where id = %s", [paper_id]).fetchone()
    assert row is not None
    return Paper(**row)


@router.get("/me/usage")
def my_usage(user: CurrentUser, db: Database) -> Usage:
    row = db.execute(
        """select coalesce(sum(papers), 0) as papers from llm_usage
           where user_id = %s and month = date_trunc('month', now())::date""",
        [user.id],
    ).fetchone()
    assert row is not None
    return Usage(
        pdf_bytes_used=usage(db, user.id),
        pdf_bytes_allowed=ALLOWANCE_BYTES,
        papers_extracted=int(row["papers"]),
        papers_allowed=papers_per_month(),
    )


@router.post("/papers/{paper_id}/file")
async def attach_pdf(paper_id: UUID, request: Request, user: CurrentUser, db: Database) -> Paper:
    data, name = await _read_pdf(request)

    def work() -> Paper:
        project_id = owned_paper(db, paper_id, user.id)
        inspect_pdf(data, name)
        _store(db, request.app.state.storage, user.id, paper_id, data)
        touch(db, project_id)
        return _get_paper(db, paper_id)

    return await run_in_threadpool(work)


@router.get("/papers/{paper_id}/file")
def pdf_link(paper_id: UUID, request: Request, user: CurrentUser, db: Database) -> PdfLink:
    owned_paper(db, paper_id, user.id)
    return stored_pdf_link(db, request.app.state.storage, paper_id)


def stored_pdf_link(db: Connection, storage: Storage, paper_id: UUID) -> PdfLink:
    """A short-lived link to the stored PDF. The caller checks who may see it."""
    row = db.execute(
        "select storage_path from paper_files where paper_id = %s", [paper_id]
    ).fetchone()
    if row is None:
        raise HTTPException(404, "This paper has no PDF yet.")
    if row["storage_path"] is None:
        # A free copy we read but don't keep (Phase 2, Task 4).
        raise HTTPException(404, "This paper's PDF isn't stored here. Open the free copy instead.")
    return PdfLink(url=storage.signed_url(row["storage_path"]), expires_in=LINK_SECONDS)


NO_FREE_COPY = "This paper has no free copy here."
FREE_COPY_DOWN = "The free copy can't be fetched right now. Try again, or open it on its own site."
FREE_COPY_CHANGED = "The free copy online has changed since it was read. Press Read again."


@router.get("/papers/{paper_id}/free-copy")
def free_copy(paper_id: UUID, request: Request, user: CurrentUser) -> Response:
    """The free copy that was read, fetched again and passed through without being stored
    (Phase 2: we don't keep free copies). Sites like arXiv don't let browsers load their
    PDFs into another site, so the viewer gets it from here.

    Only if it is still the same file: the highlights point at the file that was read."""
    return free_copy_response(request, paper_id, lambda db: owned_paper(db, paper_id, user.id))


def free_copy_response(
    request: Request, paper_id: UUID, check: Callable[[Connection], object], *, public: bool = False
) -> Response:
    """Fetches the free copy again and passes it through. `check` raises if the caller
    may not see the paper. Public copies (the demo's) may be cached by browsers and CDNs."""
    # Not the Database dependency: that would hold a connection during the download.
    with transaction(request.app.state.pool) as db:
        check(db)
        row = db.execute(
            "select source_url, sha256, origin from paper_files where paper_id = %s",
            [paper_id],
        ).fetchone()
    if row is None or row["origin"] != "open_access" or not row["source_url"]:
        raise HTTPException(404, NO_FREE_COPY)
    try:
        data = _download(request.app.state.web, row["source_url"])
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, FREE_COPY_DOWN) from None
    if hashlib.sha256(data).hexdigest() != row["sha256"]:
        raise HTTPException(409, FREE_COPY_CHANGED)
    cache = "public, max-age=86400" if public else "private, max-age=3600"
    return Response(data, media_type="application/pdf", headers={"Cache-Control": cache})


def _download(web: httpx.Client, url: str) -> bytes:
    if not url.startswith(("https://", "http://")):
        raise ValueError(url)
    with web.stream("GET", url) as response:
        response.raise_for_status()
        parts, size = [], 0
        for part in response.iter_bytes():
            size += len(part)
            if size > MAX_FREE_COPY_BYTES:
                raise ValueError("too big")
            parts.append(part)
    return b"".join(parts)


@router.delete("/papers/{paper_id}/file", status_code=204)
def remove_pdf(paper_id: UUID, request: Request, user: CurrentUser, db: Database) -> Response:
    project_id = owned_paper(db, paper_id, user.id)
    row = db.execute(
        "delete from paper_files where paper_id = %s returning storage_path", [paper_id]
    ).fetchone()
    if row is None:
        raise HTTPException(404, "This paper has no PDF yet.")
    delete_unused_files(db, request.app.state.storage, [row["storage_path"]])
    # Nothing to read any more. A job still waiting is skipped by the worker, because
    # it only works on papers marked "queued".
    db.execute(
        """update papers set status = 'none', status_reason = null, status_changed_at = now()
           where id = %s""",
        [paper_id],
    )
    touch(db, project_id)
    return Response(status_code=204)


def _identify(db: Connection, openalex: OpenAlex, info: PdfInfo) -> dict | None:
    """OpenAlex's record for the first ID whose title the PDF confirms, if any."""
    for identifier in info.candidates:
        try:
            work = openalex.work(db, identifier)
        except OpenAlexError:
            continue
        if title_in_text(work.title, info.text):
            return work.model_dump()
    return None


def _find_existing(db: Connection, project_id: UUID, fields: dict) -> dict | None:
    row = db.execute(
        f"""select {COLUMNS} from papers where project_id = %s and (
              openalex_id = %s or doi = %s or arxiv_id = %s) limit 1""",
        [project_id, fields["openalex_id"], fields["doi"], fields["arxiv_id"]],
    ).fetchone()
    return row


@router.post("/projects/{project_id}/papers/pdf")
async def add_paper_from_pdf(
    project_id: UUID, request: Request, user: CurrentUser, db: Database
) -> PdfAdded:
    data, name = await _read_pdf(request)

    def work() -> PdfAdded:
        check_owner(db, project_id, user.id)
        info = inspect_pdf(data, name)
        sha256 = hashlib.sha256(data).hexdigest()
        same_file = db.execute(
            """select p.title from paper_files f join papers p on p.id = f.paper_id
               where p.project_id = %s and f.sha256 = %s limit 1""",
            [project_id, sha256],
        ).fetchone()
        if same_file:
            raise HTTPException(409, f"This PDF is already in the project: “{same_file['title']}”.")

        matched = _identify(db, request.app.state.openalex, info)
        fields = matched or {
            "openalex_id": None,
            "doi": None,
            "arxiv_id": None,
            "title": info.metadata_title or title_from_file_name(name),
            "authors": info.metadata_authors,
            "year": None,
            "venue": None,
            "type": None,
            "abstract": None,
        }
        paper = insert_paper(db, project_id, fields, "pdf")
        result = "added"
        if paper is None:
            existing = _find_existing(db, project_id, fields)
            assert existing is not None
            if existing["has_pdf"]:
                raise HTTPException(
                    409, f"This paper is already in the project, with a PDF: “{existing['title']}”."
                )
            paper, result = Paper(**existing), "attached"
        _store(db, request.app.state.storage, user.id, paper.id, data)
        touch(db, project_id)
        return PdfAdded(result=result, matched=matched is not None, paper=_get_paper(db, paper.id))

    return await run_in_threadpool(work)
