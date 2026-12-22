"""Notes in a project. Every query checks that the project belongs to the user."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from psycopg import Connection
from pydantic import BaseModel, ConfigDict, StringConstraints

from researchgraph_api.deps import CurrentUser, Database
from researchgraph_api.routes.papers import check_owner, touch
from researchgraph_api.tags import Tags

router = APIRouter(tags=["notes"])

NOTE_NOT_FOUND = "This note doesn't exist, or it isn't yours."

Title = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
# Kept as typed: spaces and line breaks in a note matter.
Body = Annotated[str, StringConstraints(max_length=100_000)]


class NewNote(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Title = ""
    body: Body = ""
    tags: Tags = []


class NoteChanges(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Title | None = None
    body: Body | None = None
    tags: Tags | None = None


class Note(BaseModel):
    id: UUID
    project_id: UUID
    title: str
    body: str
    tags: list[str]
    created_at: datetime
    updated_at: datetime


_COLUMNS = "id, project_id, title, body, tags, created_at, updated_at"


def _owned_note(db: Connection, note_id: UUID, user_id: UUID) -> UUID:
    """The note's project id, if the note belongs to this user."""
    row = db.execute(
        """select notes.project_id from notes join projects on projects.id = notes.project_id
           where notes.id = %s and projects.owner_id = %s""",
        [note_id, user_id],
    ).fetchone()
    if row is None:
        raise HTTPException(404, NOTE_NOT_FOUND)
    return row["project_id"]


@router.get("/projects/{project_id}/notes")
def list_notes(project_id: UUID, user: CurrentUser, db: Database) -> list[Note]:
    check_owner(db, project_id, user.id)
    rows = db.execute(
        f"select {_COLUMNS} from notes where project_id = %s order by updated_at desc, id",
        [project_id],
    ).fetchall()
    return [Note(**row) for row in rows]


@router.post("/projects/{project_id}/notes", status_code=201)
def create_note(project_id: UUID, new: NewNote, user: CurrentUser, db: Database) -> Note:
    check_owner(db, project_id, user.id)
    row = db.execute(
        f"""insert into notes (project_id, title, body, tags) values (%s, %s, %s, %s)
            returning {_COLUMNS}""",
        [project_id, new.title, new.body, new.tags],
    ).fetchone()
    touch(db, project_id)
    assert row is not None
    return Note(**row)


@router.patch("/notes/{note_id}")
def change_note(note_id: UUID, changes: NoteChanges, user: CurrentUser, db: Database) -> Note:
    project_id = _owned_note(db, note_id, user.id)
    fields = changes.model_dump(exclude_none=True)
    if fields:
        assignments = ", ".join(f"{name} = %s" for name in fields)  # names from our model only
        db.execute(f"update notes set {assignments} where id = %s", [*fields.values(), note_id])
        touch(db, project_id)
    row = db.execute(f"select {_COLUMNS} from notes where id = %s", [note_id]).fetchone()
    assert row is not None
    return Note(**row)


@router.delete("/notes/{note_id}", status_code=204)
def delete_note(note_id: UUID, user: CurrentUser, db: Database) -> Response:
    project_id = _owned_note(db, note_id, user.id)
    db.execute("delete from notes where id = %s", [note_id])
    touch(db, project_id)
    return Response(status_code=204)
