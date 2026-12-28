"""A paper's extracted items, and the user's corrections. See docs/PLAN.md (Phase 3).

The worker writes the AI's items. Here users read them, add their own, edit and remove.
An edited or removed AI item keeps what the AI first said (ai_value), so re-processing
never brings the AI's version back. Every query checks that the paper is the user's.
"""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from psycopg import Connection
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from researchgraph_schema import FIELD_NAMES
from researchgraph_schema.quotes import check_quote, locate

from researchgraph_api.deps import CurrentUser, Database
from researchgraph_api.highlight import Box, boxes
from researchgraph_api.processing import queue_paper
from researchgraph_api.routes.papers import COLUMNS, Paper, owned_paper, touch

router = APIRouter(tags=["extraction"])

ITEM_NOT_FOUND = "This item doesn't exist, or it isn't yours."
NO_TEXT = "This paper hasn't been read yet, so a quote can't be checked. Leave the quote empty."

FieldName = Literal[
    "research_problem",
    "method",
    "models",
    "datasets",
    "metrics",
    "findings",
    "limitations",
    "future_work",
]
assert set(FieldName.__args__) == set(FIELD_NAMES)  # type: ignore[attr-defined]

Value = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Quote = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Item(BaseModel):
    id: UUID
    field: str
    position: int
    value: str
    quote: str | None
    page: int | None
    section: str | None
    # verified, found_in_table or unverified: decided by our code, never by the AI.
    evidence: str
    # Where the quote is in its page's text, for the highlight. None when unknown.
    quote_start: int | None
    quote_end: int | None
    # ai, or user for an item the user added or edited.
    origin: str
    # True when the user changed an item the AI wrote.
    edited: bool
    updated_at: datetime
    # Where to highlight the quote on its page: [left, top, right, bottom] as fractions of
    # the page. Empty when the quote's place isn't known.
    boxes: list[Box] = []


ITEM_COLUMNS = """id, field, position, value, quote, page, section, evidence,
                  quote_start, quote_end, origin,
                  (origin = 'user' and ai_value is not null) as edited, updated_at"""


class NewItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: FieldName
    value: Value
    # Optional: the user's own source. Checked against the paper like the AI's quotes.
    quote: Quote | None = None
    page: Annotated[int, Field(ge=1, le=10_000)] | None = None

    @model_validator(mode="after")
    def page_with_quote(self):
        if (self.quote is None) != (self.page is None):
            raise ValueError("Give a quote and its page together, or neither.")
        return self


class ItemChanges(BaseModel):
    """Send only what changes. quote and page go together; both null removes the source."""

    model_config = ConfigDict(extra="forbid")
    value: Value | None = None
    quote: Quote | None = None
    page: Annotated[int, Field(ge=1, le=10_000)] | None = None

    @model_validator(mode="after")
    def page_with_quote(self):
        sent = self.model_fields_set
        if ("quote" in sent) != ("page" in sent) or (self.quote is None) != (self.page is None):
            raise ValueError("Give a quote and its page together, or neither.")
        if not sent:
            raise ValueError("Nothing to change.")
        return self


@router.get("/papers/{paper_id}")
def get_paper(paper_id: UUID, user: CurrentUser, db: Database) -> Paper:
    owned_paper(db, paper_id, user.id)
    return read_paper(db, paper_id)


def read_paper(db: Connection, paper_id: UUID) -> Paper:
    """One paper. The caller checks who may see it."""
    row = db.execute(f"select {COLUMNS} from papers where id = %s", [paper_id]).fetchone()
    assert row is not None
    return Paper(**row)


@router.get("/papers/{paper_id}/items")
def list_items(paper_id: UUID, user: CurrentUser, db: Database) -> list[Item]:
    owned_paper(db, paper_id, user.id)
    return read_items(db, paper_id)


def read_items(db: Connection, paper_id: UUID) -> list[Item]:
    """A paper's shown items, with highlight boxes. The caller checks who may see them."""
    rows = db.execute(
        f"""select {ITEM_COLUMNS} from extracted_items
            where paper_id = %s and not hidden
            order by array_position(%s::text[], field), position, created_at""",
        [paper_id, list(FIELD_NAMES)],
    ).fetchall()
    items = [Item(**row) for row in rows]
    _add_boxes(db, paper_id, items)
    return items


def _add_boxes(db: Connection, paper_id: UUID, items: list[Item]) -> None:
    """Highlight boxes for items whose quote was found. A quote the user typed is found
    here, by the same rule the worker uses for the AI's quotes."""
    wanted = [i for i in items if i.quote and i.page and i.evidence != "unverified"]
    if not wanted:
        return
    text = db.execute(
        """select t.pages, t.lines from paper_texts t
           join paper_files f on f.sha256 = t.sha256 where f.paper_id = %s""",
        [paper_id],
    ).fetchone()
    if text is None:
        return
    pages, lines = text["pages"], text["lines"]
    for item in wanted:
        if item.page > len(pages):
            continue
        page = pages[item.page - 1]
        span = (item.quote_start, item.quote_end)
        if span[0] is None or span[1] is None:
            found = locate(item.quote, page["text"])
            if found is None:
                continue
            span = found
        item.boxes = boxes(lines, item.page, span[0], span[1], page["width"], page["height"])


@router.post("/papers/{paper_id}/items", status_code=201)
def add_item(paper_id: UUID, new: NewItem, user: CurrentUser, db: Database) -> Item:
    project_id = owned_paper(db, paper_id, user.id)
    evidence, page = _check(db, paper_id, new.quote, new.page)
    row = db.execute(
        f"""insert into extracted_items (paper_id, field, position, value, quote, page,
                                         evidence, origin)
            values (%s, %s,
                    (select coalesce(max(position), -1) + 1 from extracted_items
                     where paper_id = %s and field = %s),
                    %s, %s, %s, %s, 'user')
            returning {ITEM_COLUMNS}""",
        [paper_id, new.field, paper_id, new.field, new.value, new.quote, page, evidence],
    ).fetchone()
    touch(db, project_id)
    return Item(**row)


@router.patch("/items/{item_id}")
def change_item(item_id: UUID, changes: ItemChanges, user: CurrentUser, db: Database) -> Item:
    paper_id, project_id = _owned_item(db, item_id, user.id)
    sent = changes.model_fields_set
    updates = {"origin": "user"}
    if "value" in sent and changes.value is not None:
        updates["value"] = changes.value
    if "quote" in sent:
        evidence, page = _check(db, paper_id, changes.quote, changes.page)
        # The highlight position is worked out again by the worker's rules (Task 3).
        updates |= {"quote": changes.quote, "page": page, "evidence": evidence,
                    "quote_start": None, "quote_end": None}  # fmt: skip
    assignments = ", ".join(f"{column} = %({column})s" for column in updates)
    row = db.execute(
        f"""update extracted_items
            set {assignments},
                -- What the AI first said, kept the first time the user edits its item.
                ai_value = case when origin = 'ai' then value else ai_value end,
                updated_at = now()
            where id = %(id)s
            returning {ITEM_COLUMNS}""",
        updates | {"id": item_id},
    ).fetchone()
    touch(db, project_id)
    return Item(**row)


@router.delete("/items/{item_id}", status_code=204)
def remove_item(item_id: UUID, user: CurrentUser, db: Database) -> Response:
    """An item the AI wrote is hidden, so re-processing doesn't bring it back.
    An item the user added is deleted."""
    _, project_id = _owned_item(db, item_id, user.id)
    db.execute(
        """update extracted_items set hidden = true, updated_at = now()
           where id = %s and (origin = 'ai' or ai_value is not null)""",
        [item_id],
    )
    db.execute(
        "delete from extracted_items where id = %s and origin = 'user' and ai_value is null",
        [item_id],
    )
    touch(db, project_id)
    return Response(status_code=204)


@router.post("/papers/{paper_id}/confirm-pdf")
def confirm_pdf(paper_id: UUID, user: CurrentUser, db: Database) -> Paper:
    """ "Yes, this PDF is this paper" after the worker warned that its title wasn't found.
    The paper goes back in line, and this time it is extracted."""
    project_id = owned_paper(db, paper_id, user.id)
    db.execute("update papers set pdf_confirmed = true where id = %s", [paper_id])
    row = db.execute("select extraction from papers where id = %s", [paper_id]).fetchone()
    if row is not None and row["extraction"] == "mismatch":
        queue_paper(db, paper_id)
    touch(db, project_id)
    row = db.execute(f"select {COLUMNS} from papers where id = %s", [paper_id]).fetchone()
    assert row is not None
    return Paper(**row)


def _owned_item(db: Connection, item_id: UUID, user_id: UUID) -> tuple[UUID, UUID]:
    """The item's paper and project, if the item is in one of this user's projects and
    not removed."""
    row = db.execute(
        """select i.paper_id, p.project_id from extracted_items i
           join papers p on p.id = i.paper_id
           join projects pr on pr.id = p.project_id
           where i.id = %s and pr.owner_id = %s and not i.hidden""",
        [item_id, user_id],
    ).fetchone()
    if row is None:
        raise HTTPException(404, ITEM_NOT_FOUND)
    return row["paper_id"], row["project_id"]


def _check(
    db: Connection, paper_id: UUID, quote: str | None, page: int | None
) -> tuple[str, int | None]:
    """Evidence for a quote the user typed, checked like the AI's: (evidence, page).
    Without a quote the item has no source, so it is 'unverified'."""
    if quote is None or page is None:
        return "unverified", None
    row = db.execute(
        """select t.pages from paper_files f join paper_texts t on t.sha256 = f.sha256
           where f.paper_id = %s""",
        [paper_id],
    ).fetchone()
    if row is None:
        raise HTTPException(409, NO_TEXT)
    pages = [p["text"] for p in row["pages"]]
    if page > len(pages):
        raise HTTPException(422, f"This paper has {len(pages)} pages.")
    result = check_quote(quote, page, pages)
    return ("verified", result.page) if result.verified else ("unverified", page)
