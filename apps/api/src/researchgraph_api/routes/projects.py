"""Projects. Every query includes the owner, so nobody can reach another person's project."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, StringConstraints

from researchgraph_api.deps import CurrentUser, Database
from researchgraph_api.storage import delete_unused_files

router = APIRouter(prefix="/projects", tags=["projects"])

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]

# One message for "doesn't exist" and "belongs to someone else", so the API
# never reveals that someone else's project exists.
NOT_FOUND = "This project doesn't exist, or it isn't yours."


class NewProject(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name
    description: Description = ""


class ProjectChanges(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name | None = None
    description: Description | None = None


class Project(BaseModel):
    id: UUID
    name: str
    description: str
    paper_count: int
    created_at: datetime
    updated_at: datetime


_SELECT = """
    select p.id, p.name, p.description, p.created_at, p.updated_at,
           (select count(*) from papers where papers.project_id = p.id) as paper_count
    from projects p
"""


@router.get("")
def list_projects(user: CurrentUser, db: Database) -> list[Project]:
    rows = db.execute(
        _SELECT + " where p.owner_id = %s order by p.updated_at desc", [user.id]
    ).fetchall()
    return [Project(**row) for row in rows]


@router.post("", status_code=201)
def create_project(new: NewProject, user: CurrentUser, db: Database) -> Project:
    row = db.execute(
        "insert into projects (owner_id, name, description) values (%s, %s, %s) returning id",
        [user.id, new.name, new.description],
    ).fetchone()
    assert row is not None
    return get_project(row["id"], user, db)


@router.get("/{project_id}")
def get_project(project_id: UUID, user: CurrentUser, db: Database) -> Project:
    row = db.execute(_SELECT + " where p.id = %s and p.owner_id = %s", [project_id, user.id])
    found = row.fetchone()
    if found is None:
        raise HTTPException(404, NOT_FOUND)
    return Project(**found)


@router.patch("/{project_id}")
def change_project(
    project_id: UUID, changes: ProjectChanges, user: CurrentUser, db: Database
) -> Project:
    fields = changes.model_dump(exclude_none=True)
    if fields:
        assignments = ", ".join(f"{name} = %s" for name in fields)  # names come from the model
        updated = db.execute(
            f"update projects set {assignments} where id = %s and owner_id = %s",
            [*fields.values(), project_id, user.id],
        )
        if updated.rowcount == 0:
            raise HTTPException(404, NOT_FOUND)
    return get_project(project_id, user, db)


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: UUID, request: Request, user: CurrentUser, db: Database) -> Response:
    """Also deletes the project's papers and notes (see the migration's "on delete cascade"),
    and its PDFs, unless another of the user's projects uses the same file."""
    paths = [
        row["storage_path"]
        for row in db.execute(
            """select f.storage_path from paper_files f join papers p on p.id = f.paper_id
               join projects pr on pr.id = p.project_id
               where pr.id = %s and pr.owner_id = %s and f.storage_path is not null""",
            [project_id, user.id],
        )
    ]
    deleted = db.execute(
        "delete from projects where id = %s and owner_id = %s", [project_id, user.id]
    )
    if deleted.rowcount == 0:
        raise HTTPException(404, NOT_FOUND)
    delete_unused_files(db, request.app.state.storage, paths)
    return Response(status_code=204)
