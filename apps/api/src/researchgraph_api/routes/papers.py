"""Papers in a project. Every query checks that the project belongs to the user."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from psycopg import Connection
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from researchgraph_api.deps import CurrentUser, Database
from researchgraph_api.identifiers import Identifier, parse_identifier
from researchgraph_api.openalex import OpenAlex
from researchgraph_api.routes.projects import NOT_FOUND
from researchgraph_api.storage import delete_unused_files

router = APIRouter(tags=["papers"])

ALREADY_ADDED = "This paper is already in this project."


PAPER_NOT_FOUND = "This paper doesn't exist, or it isn't yours."

Tag = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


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
    tags: Annotated[list[Tag], Field(max_length=20)]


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


COLUMNS = """id, openalex_id, doi, arxiv_id, title, authors, year, venue, type,
              abstract, tags, source, created_at,
              exists (select 1 from paper_files f where f.paper_id = papers.id) as has_pdf"""


def check_owner(db: Connection, project_id: UUID, user_id: UUID) -> None:
    found = db.execute(
        "select 1 from projects where id = %s and owner_id = %s", [project_id, user_id]
    ).fetchone()
    if found is None:
        raise HTTPException(404, NOT_FOUND)


@router.get("/projects/{project_id}/papers")
def list_papers(project_id: UUID, user: CurrentUser, db: Database) -> list[Paper]:
    check_owner(db, project_id, user.id)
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
                                        year, venue, type, abstract, tags, source)
                    values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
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
                ],
            ).fetchone()
    except UniqueViolation:
        return None
    assert row is not None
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
    # The same tag twice, in any case, is kept once: "NLP" and "nlp" are one tag.
    tags: list[str] = []
    for tag in changes.tags:
        if tag.casefold() not in (t.casefold() for t in tags):
            tags.append(tag)
    row = db.execute(
        f"update papers set tags = %s where id = %s returning {COLUMNS}", [tags, paper_id]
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
        for r in db.execute("select storage_path from paper_files where paper_id = %s", [paper_id])
    ]
    db.execute("delete from papers where id = %s", [paper_id])
    delete_unused_files(db, request.app.state.storage, paths)
    touch(db, project_id)
    return Response(status_code=204)
