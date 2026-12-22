"""Papers in a project. Every query checks that the project belongs to the user."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from psycopg import Connection
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, ConfigDict, StringConstraints

from researchgraph_api.deps import CurrentUser, Database
from researchgraph_api.openalex import OpenAlex
from researchgraph_api.routes.projects import NOT_FOUND

router = APIRouter(tags=["papers"])

ALREADY_ADDED = "This paper is already in this project."


class NewPaper(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # Task 6 adds DOI and arXiv ID here.
    openalex_id: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)]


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


_COLUMNS = """id, openalex_id, doi, arxiv_id, title, authors, year, venue, type,
              abstract, tags, source, created_at"""


def _check_owner(db: Connection, project_id: UUID, user_id: UUID) -> None:
    found = db.execute(
        "select 1 from projects where id = %s and owner_id = %s", [project_id, user_id]
    ).fetchone()
    if found is None:
        raise HTTPException(404, NOT_FOUND)


@router.get("/projects/{project_id}/papers")
def list_papers(project_id: UUID, user: CurrentUser, db: Database) -> list[Paper]:
    _check_owner(db, project_id, user.id)
    rows = db.execute(
        f"select {_COLUMNS} from papers where project_id = %s order by created_at desc",
        [project_id],
    ).fetchall()
    return [Paper(**row) for row in rows]


@router.post("/projects/{project_id}/papers", status_code=201)
def add_paper(
    project_id: UUID, new: NewPaper, request: Request, user: CurrentUser, db: Database
) -> Paper:
    _check_owner(db, project_id, user.id)
    openalex: OpenAlex = request.app.state.openalex
    work = openalex.work(db, new.openalex_id)
    try:
        # A savepoint: if this insert fails, the rest of the request's work stays.
        with db.transaction():
            row = db.execute(
                f"""insert into papers (project_id, openalex_id, doi, arxiv_id, title, authors,
                                        year, venue, type, abstract, source)
                    values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'search')
                    returning {_COLUMNS}""",
                [
                    project_id,
                    work.openalex_id,
                    work.doi,
                    work.arxiv_id,
                    work.title,
                    work.authors,
                    work.year,
                    work.venue,
                    work.type,
                    work.abstract,
                ],
            ).fetchone()
    except UniqueViolation:
        # Same OpenAlex ID, DOI or arXiv ID as a paper already in the project.
        raise HTTPException(409, ALREADY_ADDED) from None
    db.execute("update projects set updated_at = now() where id = %s", [project_id])
    assert row is not None
    return Paper(**row)
