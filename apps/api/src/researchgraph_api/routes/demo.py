"""The public demo project (Phase 6): read-only, no account needed.

Only GET routes, and only for the one project marked `is_demo`. They reuse the owner
routes' read helpers, so the demo shows exactly what its owner sees. Nothing here writes:
the demo's graph is the one last built when its owner opened the Graph tab.
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from psycopg import Connection
from pydantic import BaseModel

from researchgraph_api.deps import Database
from researchgraph_api.routes.compare import (
    Comparison,
    comparison,
    csv_response,
    markdown_response,
)
from researchgraph_api.routes.extraction import Item, read_items, read_paper
from researchgraph_api.routes.files import (
    PdfLink,
    free_copy_response,
    stored_pdf_link,
)
from researchgraph_api.routes.graph import Entity, Graph, read_entity, read_graph
from researchgraph_api.routes.papers import Paper, read_papers

router = APIRouter(prefix="/demo")

NO_DEMO = "The demo project isn't available right now."
NOT_IN_DEMO = "This paper isn't part of the demo."


class DemoProject(BaseModel):
    id: UUID
    name: str
    description: str


class Demo(BaseModel):
    project: DemoProject
    papers: list[Paper]


def demo_project(db: Connection) -> DemoProject:
    row = db.execute("select id, name, description from projects where is_demo").fetchone()
    if row is None:
        raise HTTPException(404, NO_DEMO)
    return DemoProject(**row)


def _demo_paper(db: Connection, paper_id: UUID) -> None:
    found = db.execute(
        """select 1 from papers join projects on projects.id = papers.project_id
           where papers.id = %s and projects.is_demo""",
        [paper_id],
    ).fetchone()
    if found is None:
        raise HTTPException(404, NOT_IN_DEMO)


@router.get("")
def demo(db: Database) -> Demo:
    project = demo_project(db)
    return Demo(project=project, papers=read_papers(db, project.id))


@router.get("/papers/{paper_id}")
def demo_paper(paper_id: UUID, db: Database) -> Paper:
    _demo_paper(db, paper_id)
    return read_paper(db, paper_id)


@router.get("/papers/{paper_id}/items")
def demo_items(paper_id: UUID, db: Database) -> list[Item]:
    _demo_paper(db, paper_id)
    return read_items(db, paper_id)


@router.get("/papers/{paper_id}/file")
def demo_pdf_link(paper_id: UUID, request: Request, db: Database) -> PdfLink:
    _demo_paper(db, paper_id)
    return stored_pdf_link(db, request.app.state.storage, paper_id)


@router.get("/papers/{paper_id}/free-copy")
def demo_free_copy(paper_id: UUID, request: Request) -> Response:
    return free_copy_response(request, paper_id, lambda db: _demo_paper(db, paper_id), public=True)


@router.get("/compare")
def demo_compare(db: Database, papers: str | None = None) -> Comparison:
    return comparison(db, demo_project(db).id, papers)


@router.get("/compare.csv")
def demo_compare_csv(db: Database, papers: str | None = None) -> Response:
    return csv_response(db, demo_project(db).id, papers)


@router.get("/compare.md")
def demo_compare_markdown(db: Database, papers: str | None = None) -> Response:
    return markdown_response(db, demo_project(db).id, papers)


@router.get("/graph")
def demo_graph(db: Database) -> Graph:
    return read_graph(db, demo_project(db).id)


@router.get("/entities/{entity_id}")
def demo_entity(entity_id: UUID, db: Database) -> Entity:
    return read_entity(db, demo_project(db).id, entity_id)
