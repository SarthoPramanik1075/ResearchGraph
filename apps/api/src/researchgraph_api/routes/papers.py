"""Papers in a project. Every query checks that the project belongs to the user."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from psycopg import Connection
from psycopg.errors import UniqueViolation
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

from researchgraph_api.deps import CurrentUser, Database
from researchgraph_api.identifiers import Identifier, parse_identifier
from researchgraph_api.openalex import OpenAlex
from researchgraph_api.processing import send_job
from researchgraph_api.routes.projects import NOT_FOUND
from researchgraph_api.storage import delete_unused_files
from researchgraph_api.tags import Tags

router = APIRouter(tags=["papers"])

ALREADY_ADDED = "This paper is already in this project."


PAPER_NOT_FOUND = "This paper doesn't exist, or it isn't yours."


class NewPaper(BaseModel):
    """Exactly one of the two: the search sends openalex_id, the "DOI / arXiv" box
    sends identifier, which can be a DOI, an arXiv ID or an OpenAlex ID in any form."""

    model_config = ConfigDict(extra="forbid")
    openalex_id: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)] | None = (
        None
    )
    identifier: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = (
        None
    )

    @model_validator(mode="after")
    def exactly_one(self):
        if (self.openalex_id is None) == (self.identifier is None):
            raise ValueError("Send either openalex_id or identifier.")
        return self


class PaperChanges(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tags: Tags


class Paper(BaseModel):
    id: UUID
    openalex_id: str | None
    doi: str | None
    arxiv_id: str | None
    title: str
    authors: list[str]
    year: int | None
    venue: str | None
    type: str | None
    abstract: str | None
    tags: list[str]
    source: str
    created_at: datetime
    has_pdf: bool
    # The free copy online that was read, for papers without an uploaded PDF.
    pdf_url: str | None
    # Phase 2: where the paper is in the background pipeline.
    status: str
    status_reason: str | None
    page_count: int | None
    section_count: int | None
    # Phase 3: what happened to extraction, and how many items are shown.
    extraction: str
    extraction_reason: str | None
    item_count: int


COLUMNS = """id, openalex_id, doi, arxiv_id, title, authors, year, venue, type,
              abstract, tags, source, created_at,
              exists (select 1 from paper_files f where f.paper_id = papers.id) as has_pdf,
              (select f.source_url from paper_files f
               where f.paper_id = papers.id and f.origin = 'open_access') as pdf_url,
              status, status_reason,
              (select t.page_count from paper_files f join paper_texts t on t.sha256 = f.sha256
               where f.paper_id = papers.id) as page_count,
              (select jsonb_array_length(t.sections) from paper_files f
               join paper_texts t on t.sha256 = f.sha256
               where f.paper_id = papers.id) as section_count,
              extraction, extraction_reason,
              (select count(*) from extracted_items i
               where i.paper_id = papers.id and not i.hidden) as item_count"""


def check_owner(db: Connection, project_id: UUID, user_id: UUID) -> None:
    found = db.execute(
        "select 1 from projects where id = %s and owner_id = %s", [project_id, user_id]
    ).fetchone()
    if found is None:
        raise HTTPException(404, NOT_FOUND)


@router.get("/projects/{project_id}/papers")
def list_papers(project_id: UUID, user: CurrentUser, db: Database) -> list[Paper]:
    check_owner(db, project_id, user.id)
    return read_papers(db, project_id)


def read_papers(db: Connection, project_id: UUID) -> list[Paper]:
    """A project's papers, newest first. The caller checks who may see them."""
    rows = db.execute(
        f"select {COLUMNS} from papers where project_id = %s order by created_at desc",
        [project_id],
    ).fetchall()
    return [Paper(**row) for row in rows]


@router.post("/projects/{project_id}/papers", status_code=201)
def add_paper(
    project_id: UUID, new: NewPaper, request: Request, user: CurrentUser, db: Database
) -> Paper:
    check_owner(db, project_id, user.id)
    if new.openalex_id is not None:
        identifier = parse_identifier(new.openalex_id)
        if identifier is None or identifier.kind != "openalex":
            raise HTTPException(422, "That isn't an OpenAlex ID.")
        source = "search"
    else:
        identifier = parse_identifier(new.identifier or "")
        if identifier is None:
            raise HTTPException(422, "That doesn't look like a DOI or an arXiv ID.")
        source = "id"
    return _insert(db, project_id, identifier, source, request.app.state.openalex)


def _insert(
    db: Connection, project_id: UUID, identifier: Identifier, source: str, openalex: OpenAlex
) -> Paper:
    work = openalex.work(db, identifier)
    paper = insert_paper(db, project_id, work.model_dump(), source)
    if paper is None:
        # Same OpenAlex ID, DOI or arXiv ID as a paper already in the project.
        raise HTTPException(409, ALREADY_ADDED)
    touch(db, project_id)
    return paper


def insert_paper(
    db: Connection, project_id: UUID, fields: dict, source: str, tags: list[str] | None = None
) -> Paper | None:
    """None if the project already has this paper (same OpenAlex ID, DOI or arXiv ID)."""
    try:
        # A savepoint: if this insert fails, the rest of the request's work stays.
        with db.transaction():
            row = db.execute(
                f"""insert into papers (project_id, openalex_id, doi, arxiv_id, title, authors,
                                        year, venue, type, abstract, tags, source, status,
                                        oa_locations)
                    values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'queued', %s)
                    returning {COLUMNS}""",
                [
                    project_id,
                    fields["openalex_id"],
                    fields["doi"],
                    fields["arxiv_id"],
                    fields["title"],
                    fields["authors"],
                    fields["year"],
                    fields["venue"],
                    fields["type"],
                    fields["abstract"],
                    tags or [],
                    source,
                    Jsonb(fields.get("oa_locations") or []),
                ],
            ).fetchone()
            assert row is not None
            # A new paper goes straight in line: the worker reads its PDF or looks for
            # a free one. Same savepoint, so there is never a job without a paper.
            send_job(db, row["id"])
    except UniqueViolation:
        return None
    return Paper(**row)


def touch(db: Connection, project_id: UUID) -> None:
    """The dashboard shows when a project last changed."""
    db.execute("update projects set updated_at = now() where id = %s", [project_id])


def owned_paper(db: Connection, paper_id: UUID, user_id: UUID) -> UUID:
    """The paper's project id, if the paper belongs to this user."""
    row = db.execute(
        """select papers.project_id from papers join projects on projects.id = papers.project_id
           where papers.id = %s and projects.owner_id = %s""",
        [paper_id, user_id],
    ).fetchone()
    if row is None:
        raise HTTPException(404, PAPER_NOT_FOUND)
    return row["project_id"]


@router.patch("/papers/{paper_id}")
def change_paper(paper_id: UUID, changes: PaperChanges, user: CurrentUser, db: Database) -> Paper:
    project_id = owned_paper(db, paper_id, user.id)
    row = db.execute(
        f"update papers set tags = %s where id = %s returning {COLUMNS}",
        [changes.tags, paper_id],
    ).fetchone()
    touch(db, project_id)
    assert row is not None
    return Paper(**row)


@router.delete("/papers/{paper_id}", status_code=204)
def remove_paper(paper_id: UUID, request: Request, user: CurrentUser, db: Database) -> Response:
    project_id = owned_paper(db, paper_id, user.id)
    # The paper's PDF row goes with it (on delete cascade); the file itself is
    # deleted from storage only if no other paper uses it.
    paths = [
        r["storage_path"]
        for r in db.execute(
            "select storage_path from paper_files where paper_id = %s and storage_path is not null",
            [paper_id],
        )
    ]
    db.execute("delete from papers where id = %s", [paper_id])
    delete_unused_files(db, request.app.state.storage, paths)
    touch(db, project_id)
    return Response(status_code=204)
