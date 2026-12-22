"""Paper search through OpenAlex."""

from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

from researchgraph_api.deps import CurrentUser, Database
from researchgraph_api.openalex import MAX_PAGE, PER_PAGE, TYPES, OpenAlex, Work

router = APIRouter(tags=["search"])

# What the website shows per page. One OpenAlex request (100 results) fills four pages.
PAGE_SIZE = 25
PAGES_PER_REQUEST = PER_PAGE // PAGE_SIZE

Year = Annotated[int | None, Query(ge=1000, le=3000)]


class SearchResults(BaseModel):
    count: int
    page: int
    page_size: int
    # The last page that can be shown: OpenAlex stops at 10,000 results.
    last_page: int
    results: list[Work]


@router.get("/search")
def search(
    request: Request,
    user: CurrentUser,
    db: Database,
    q: Annotated[str, Query(min_length=1, max_length=300)],
    year_from: Year = None,
    year_to: Year = None,
    type: Literal[TYPES] | None = None,  # type: ignore[valid-type]
    page: Annotated[int, Query(ge=1, le=MAX_PAGE * PAGES_PER_REQUEST)] = 1,
) -> SearchResults:
    query = q.strip()
    if not query:
        raise HTTPException(422, "Type some words to search for.")
    if year_from and year_to and year_from > year_to:
        raise HTTPException(422, "The first year must not be after the last year.")

    openalex: OpenAlex = request.app.state.openalex
    found = openalex.search(
        db,
        query,
        year_from=year_from,
        year_to=year_to,
        work_type=type,
        page=(page - 1) // PAGES_PER_REQUEST + 1,
    )
    start = (page - 1) % PAGES_PER_REQUEST * PAGE_SIZE
    shown = min(found.count, MAX_PAGE * PER_PAGE)
    return SearchResults(
        count=found.count,
        page=page,
        page_size=PAGE_SIZE,
        last_page=max(1, -(-shown // PAGE_SIZE)),
        results=found.works[start : start + PAGE_SIZE],
    )
