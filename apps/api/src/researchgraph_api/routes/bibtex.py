"""BibTeX import and export for a project."""

import re
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, StringConstraints

from researchgraph_api.bibtex import BibEntry, Problem, parse_bibtex, to_bibtex
from researchgraph_api.deps import CurrentUser, Database
from researchgraph_api.identifiers import Identifier
from researchgraph_api.openalex import OpenAlex, OpenAlexError, Work
from researchgraph_api.routes.papers import COLUMNS, check_owner, insert_paper, touch

router = APIRouter(tags=["bibtex"])

MAX_BYTES = 1_000_000
MAX_ENTRIES = 500


class BibtexFile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bibtex: Annotated[str, StringConstraints(max_length=MAX_BYTES)]


class ProblemOut(BaseModel):
    entry: str
    reason: str


class ImportSummary(BaseModel):
    added: int
    already_here: int
    problems: list[ProblemOut]
    # Set when OpenAlex couldn't be asked: papers then have only what the file says.
    note: str | None = None


def _identifiers(entry: BibEntry) -> list[Identifier]:
    found = []
    if entry.openalex_id:
        found.append(Identifier("openalex", entry.openalex_id))
    if entry.doi:
        found.append(Identifier("doi", entry.doi))
    if entry.arxiv_id:
        found.append(Identifier("arxiv", entry.arxiv_id))
    return found


def _same_title(title: str) -> str:
    return re.sub(r"\W+", "", title.casefold())


def _merge(entry: BibEntry, work: Work | None) -> dict:
    """What the file says wins. OpenAlex only fills in what the file leaves empty."""
    fields = {
        "openalex_id": entry.openalex_id,
        "doi": entry.doi,
        "arxiv_id": entry.arxiv_id,
        "title": entry.title,
        "authors": entry.authors,
        "year": entry.year,
        "venue": entry.venue,
        "type": entry.type,
        "abstract": entry.abstract,
    }
    if work is not None:
        for name, value in work.model_dump().items():
            if not fields.get(name):
                fields[name] = value
    return fields


@router.post("/projects/{project_id}/papers/bibtex")
def import_bibtex(
    project_id: UUID, file: BibtexFile, request: Request, user: CurrentUser, db: Database
) -> ImportSummary:
    check_owner(db, project_id, user.id)
    entries, problems = parse_bibtex(file.bibtex)
    if not entries and not problems:
        raise HTTPException(422, "This file has no BibTeX entries.")
    if len(entries) > MAX_ENTRIES:
        raise HTTPException(
            422, f"This file has {len(entries)} entries. Import at most {MAX_ENTRIES} at a time."
        )

    # One batch lookup for every ID in the file, instead of one request per paper.
    openalex: OpenAlex = request.app.state.openalex
    note = None
    try:
        works = openalex.works_by_ids(db, [i for e in entries for i in _identifiers(e)])
    except OpenAlexError as error:
        works = []
        note = f"{error.message} Papers were added with only what the file says."
    by_id: dict[tuple[str, str], Work] = {}
    for work in works:
        by_id[("openalex", work.openalex_id)] = work
        if work.doi:
            by_id.setdefault(("doi", work.doi), work)
        if work.arxiv_id:
            by_id.setdefault(("arxiv", work.arxiv_id), work)

    # Papers without any ID can only be recognised by their title.
    titles = {
        _same_title(row["title"])
        for row in db.execute("select title from papers where project_id = %s", [project_id])
    }
    added = already_here = 0
    for entry in entries:
        match = next((w for i in _identifiers(entry) if (w := by_id.get((i.kind, i.value)))), None)
        fields = _merge(entry, match)
        if not fields["title"]:
            reason = (
                "It has no title, and OpenAlex doesn't know its DOI or arXiv ID."
                if _identifiers(entry)
                else "It has no title."
            )
            problems.append(Problem(entry.key, reason))
            continue
        has_id = any(fields[k] for k in ("openalex_id", "doi", "arxiv_id"))
        title = _same_title(fields["title"])
        if not has_id and title in titles:
            already_here += 1
            continue
        if insert_paper(db, project_id, fields, "bibtex", entry.tags) is None:
            already_here += 1
            continue
        titles.add(title)
        added += 1

    if added:
        touch(db, project_id)
    return ImportSummary(
        added=added,
        already_here=already_here,
        problems=[ProblemOut(entry=p.entry, reason=p.reason) for p in problems],
        note=note,
    )


def _file_name(project_name: str) -> str:
    name = re.sub(r"[^A-Za-z0-9]+", "-", project_name).strip("-").lower()
    return f"{name or 'project'}.bib"


@router.get("/projects/{project_id}/bibtex")
def export_bibtex(project_id: UUID, user: CurrentUser, db: Database) -> Response:
    check_owner(db, project_id, user.id)
    project = db.execute("select name from projects where id = %s", [project_id]).fetchone()
    assert project is not None
    papers = db.execute(
        f"select {COLUMNS} from papers where project_id = %s order by created_at, id",
        [project_id],
    ).fetchall()
    return Response(
        to_bibtex(papers),
        media_type="application/x-bibtex; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{_file_name(project["name"])}"'},
    )
