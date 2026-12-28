"""Phase 4: papers side by side, from their extracted items, and the table as CSV or Markdown.

Nothing is extracted here: the table shows the items the worker and the user stored
(Phase 3), without removed ones. See docs/PLAN_PHASE4.md.
"""

import csv
import html
import io
import re
from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from psycopg import Connection
from pydantic import BaseModel

from researchgraph_api.deps import CurrentUser, Database
from researchgraph_api.routes.papers import check_owner

router = APIRouter(tags=["compare"])

# The columns, in order. The research problem, future work and the rest stay on each
# paper's page: these are what a literature review compares.
FIELDS = ("method", "models", "datasets", "metrics", "findings", "limitations")
LABELS = {
    "method": "Method",
    "models": "Models",
    "datasets": "Datasets",
    "metrics": "Metrics",
    "findings": "Key findings",
    "limitations": "Limitations",
}
MAX_PAPERS = 30
NOT_HERE = "Some of these papers aren't in this project."
TOO_MANY = f"Compare at most {MAX_PAPERS} papers at once."
BAD_LIST = "The list of papers isn't valid."


class ComparedItem(BaseModel):
    id: UUID
    field: str
    value: str
    page: int | None
    # verified, found_in_table or unverified (decided by our code).
    evidence: str
    origin: str
    edited: bool


class ComparedPaper(BaseModel):
    id: UUID
    title: str
    year: int | None
    authors: list[str]
    status: str
    extraction: str
    extraction_reason: str | None
    items: list[ComparedItem]


class Comparison(BaseModel):
    fields: list[str]
    papers: list[ComparedPaper]


def _chosen(papers: str | None) -> list[UUID] | None:
    if papers is None or not papers.strip():
        return None
    try:
        ids = list(dict.fromkeys(UUID(part.strip()) for part in papers.split(",") if part.strip()))
    except ValueError:
        raise HTTPException(422, BAD_LIST) from None
    if len(ids) > MAX_PAPERS:
        raise HTTPException(422, TOO_MANY)
    return ids


def comparison(db: Connection, project_id: UUID, papers: str | None) -> Comparison:
    """The chosen papers in the order given; without a choice, the papers that have items."""
    chosen = _chosen(papers)
    if chosen is None:
        rows = db.execute(
            """select id, title, year, authors, status, extraction, extraction_reason
               from papers p where project_id = %s
                 and exists (select 1 from extracted_items i
                             where i.paper_id = p.id and not i.hidden)
               order by created_at, id limit %s""",
            [project_id, MAX_PAPERS],
        ).fetchall()
    else:
        found = {
            row["id"]: row
            for row in db.execute(
                """select id, title, year, authors, status, extraction, extraction_reason
                   from papers where project_id = %s and id = any(%s)""",
                [project_id, chosen],
            ).fetchall()
        }
        if len(found) != len(chosen):
            raise HTTPException(404, NOT_HERE)
        rows = [found[paper_id] for paper_id in chosen]

    items: dict[UUID, list[ComparedItem]] = {row["id"]: [] for row in rows}
    if rows:
        for item in db.execute(
            """select id, paper_id, field, value, page, evidence, origin,
                      (origin = 'user' and ai_value is not null) as edited
               from extracted_items
               where paper_id = any(%s) and not hidden and field = any(%s)
               order by array_position(%s::text[], field), position, created_at""",
            [list(items), list(FIELDS), list(FIELDS)],
        ).fetchall():
            items[item["paper_id"]].append(ComparedItem(**item))
    return Comparison(
        fields=list(FIELDS),
        papers=[ComparedPaper(**row, items=items[row["id"]]) for row in rows],
    )


@router.get("/projects/{project_id}/compare")
def compare(
    project_id: UUID, user: CurrentUser, db: Database, papers: str | None = None
) -> Comparison:
    check_owner(db, project_id, user.id)
    return comparison(db, project_id, papers)


# --- exports ------------------------------------------------------------------------------


def _with_evidence(item: ComparedItem) -> str:
    """The value as exported: never shown as checked when its quote wasn't found."""
    if item.page is None:
        return f"{item.value} (no source)"
    suffix = " (unverified)" if item.evidence == "unverified" else ""
    return f"{item.value} (p.{item.page}){suffix}"


def _cells(paper: ComparedPaper) -> list[list[str]]:
    return [[_with_evidence(i) for i in paper.items if i.field == field] for field in FIELDS]


def _paper_name(paper: ComparedPaper) -> str:
    return f"{paper.title} ({paper.year})" if paper.year else paper.title


def _note(paper: ComparedPaper) -> str:
    """Why a row has no AI values, so an empty cell isn't read as 'not in the paper'."""
    if paper.extraction == "done":
        return ""
    return paper.extraction_reason or "Not extracted yet."


def _safe_for_spreadsheets(text: str) -> str:
    """A cell starting with = + - @ would run as a formula in Excel or Sheets."""
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def to_csv(table: Comparison) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Paper", *(LABELS[f] for f in FIELDS), "Note"])
    for paper in table.papers:
        row = [_paper_name(paper), *("; ".join(cell) for cell in _cells(paper)), _note(paper)]
        writer.writerow([_safe_for_spreadsheets(cell) for cell in row])
    return out.getvalue()


def _md(text: str) -> str:
    """One table cell: no line breaks, no column breaks, no HTML."""
    text = html.escape(" ".join(text.split()), quote=False)
    return text.replace("|", "\\|")


def to_markdown(table: Comparison, project_name: str) -> str:
    today = datetime.now(UTC).date().isoformat()
    lines = [
        f"# {_md(project_name)}: comparison",
        "",
        f"Exported from ResearchGraph on {today}. (p.N) is the page of the supporting quote; "
        "(unverified) means the quote was not found in the PDF, so check it yourself.",
        "",
        "| Paper | " + " | ".join(LABELS[f] for f in FIELDS) + " | Note |",
        "|" + " --- |" * (len(FIELDS) + 2),
    ]
    for paper in table.papers:
        cells = ["<br>".join(_md(value) for value in cell) for cell in _cells(paper)]
        lines.append(
            f"| {_md(_paper_name(paper))} | " + " | ".join(cells) + f" | {_md(_note(paper))} |"
        )
    return "\n".join(lines) + "\n"


def _file_name(project_name: str, extension: str) -> str:
    name = re.sub(r"[^A-Za-z0-9]+", "-", project_name).strip("-").lower()
    return f"{name or 'project'}-comparison.{extension}"


def _project_name(db: Connection, project_id: UUID) -> str:
    row = db.execute("select name from projects where id = %s", [project_id]).fetchone()
    assert row is not None
    return row["name"]


@router.get("/projects/{project_id}/compare.csv")
def compare_csv(
    project_id: UUID, user: CurrentUser, db: Database, papers: str | None = None
) -> Response:
    check_owner(db, project_id, user.id)
    return csv_response(db, project_id, papers)


def csv_response(db: Connection, project_id: UUID, papers: str | None) -> Response:
    """The comparison as a CSV download. The caller checks who may see it."""
    table = comparison(db, project_id, papers)
    name = _file_name(_project_name(db, project_id), "csv")
    return Response(
        # A byte order mark, so Excel reads accents and symbols correctly.
        "\ufeff" + to_csv(table),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.get("/projects/{project_id}/compare.md")
def compare_markdown(
    project_id: UUID, user: CurrentUser, db: Database, papers: str | None = None
) -> Response:
    check_owner(db, project_id, user.id)
    return markdown_response(db, project_id, papers)


def markdown_response(db: Connection, project_id: UUID, papers: str | None) -> Response:
    """The comparison as a Markdown download. The caller checks who may see it."""
    table = comparison(db, project_id, papers)
    project_name = _project_name(db, project_id)
    return Response(
        to_markdown(table, project_name),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{_file_name(project_name, "md")}"'},
    )
