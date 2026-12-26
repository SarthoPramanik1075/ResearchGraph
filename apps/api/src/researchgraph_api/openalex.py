"""OpenAlex: paper search and single-paper lookups.

Costs with a free key (December 2026): $1 a day. A search costs $0.001, a
single-paper lookup is free. Every answer is saved in the openalex_cache table,
so the same search is never paid for twice within SEARCH_MAX_AGE.
"""

import re
import time
from collections.abc import Iterable
from datetime import timedelta
from typing import Any
from urllib.parse import quote, urlencode

import httpx
from psycopg import Connection
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from researchgraph_api.identifiers import Identifier

BASE_URL = "https://api.openalex.org"
# OpenAlex charges per request, not per result, so always ask for the maximum.
PER_PAGE = 100
# Paging stops at 10,000 results (page x per_page).
MAX_PAGE = 10_000 // PER_PAGE
SEARCH_MAX_AGE = timedelta(days=7)
WORK_MAX_AGE = timedelta(days=30)
# Rows older than this are deleted, to stay inside the free 500 MB database.
CACHE_KEEP = timedelta(days=30)

# The types offered in the search filter: the ones CS and ML papers use.
TYPES = ("article", "preprint", "conference-paper", "review", "book-chapter", "dissertation")

_FIELDS = ",".join(
    ["id", "doi", "display_name", "publication_year", "type", "authorships"]
    + ["primary_location", "ids", "abstract_inverted_index", "locations"]
)
# Enough free copies to try; most papers have one to three.
MAX_OA_LOCATIONS = 10
_ATTEMPTS = 3


class OpenAlexError(Exception):
    """A problem to show the user. status is the HTTP status our API answers with."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


class Work(BaseModel):
    """One paper, cleaned up into the shape of our papers table."""

    openalex_id: str
    doi: str | None
    arxiv_id: str | None
    title: str
    authors: list[str]
    year: int | None
    venue: str | None
    type: str | None
    abstract: str | None
    # Free, legal copies OpenAlex knows: {url, kind ("repository" or "publisher"), host,
    # version}. The worker tries them when the paper has no uploaded PDF.
    oa_locations: list[dict[str, str | None]] = []


class SearchPage(BaseModel):
    count: int
    works: list[Work]


def _strip_version(arxiv_id: str) -> str:
    return re.sub(r"v\d+$", "", arxiv_id)


def _doi(raw: str | None) -> str | None:
    if not raw:
        return None
    doi = raw.removeprefix("https://doi.org/").strip().lower()
    return doi if doi.startswith("10.") else None


def _arxiv_id(ids: dict[str, Any], doi: str | None) -> str | None:
    raw = ids.get("arxiv")
    if raw:
        return _strip_version(raw.rsplit("/abs/", 1)[-1])
    # arXiv's own DOIs look like 10.48550/arxiv.1512.03385.
    if doi and doi.startswith("10.48550/arxiv."):
        return _strip_version(doi.removeprefix("10.48550/arxiv."))
    return None


def _abstract(inverted: dict[str, list[int]] | None) -> str | None:
    """OpenAlex sends the abstract as {word: [positions]}; put the words back in order."""
    if not inverted:
        return None
    words = sorted((pos, word) for word, positions in inverted.items() for pos in positions)
    return " ".join(word for _, word in words) or None


def _oa_locations(raw: dict[str, Any]) -> list[dict[str, str | None]]:
    """Open-access copies with a direct PDF link. Repositories (such as arXiv or PubMed
    Central) come before publishers: they are usually easier to download from."""
    found: list[dict[str, str | None]] = []
    seen: set[str] = set()
    for location in raw.get("locations") or [raw.get("primary_location") or {}]:
        url = (location or {}).get("pdf_url")
        if not location.get("is_oa") or not isinstance(url, str) or url in seen:
            continue
        if not url.startswith(("https://", "http://")):
            continue
        seen.add(url)
        source = location.get("source") or {}
        found.append(
            {
                "url": url,
                "kind": "repository" if source.get("type") == "repository" else "publisher",
                "host": source.get("display_name"),
                "version": location.get("version"),
            }
        )
    found.sort(key=lambda location: location["kind"] != "repository")
    return found[:MAX_OA_LOCATIONS]


def to_work(raw: dict[str, Any]) -> Work | None:
    """None for a record without a title: our papers table needs one."""
    title = (raw.get("display_name") or "").strip()
    if not title:
        return None
    doi = _doi(raw.get("doi"))
    source = (raw.get("primary_location") or {}).get("source") or {}
    year = raw.get("publication_year")
    return Work(
        openalex_id=raw["id"].rsplit("/", 1)[-1],
        doi=doi,
        arxiv_id=_arxiv_id(raw.get("ids") or {}, doi),
        title=title[:1000],
        authors=[
            name
            for authorship in raw.get("authorships") or []
            if (name := (authorship.get("author") or {}).get("display_name"))
        ],
        year=year if isinstance(year, int) and 1000 <= year <= 3000 else None,
        venue=source.get("display_name"),
        type=raw.get("type"),
        abstract=_abstract(raw.get("abstract_inverted_index")),
        oa_locations=_oa_locations(raw),
    )


def search_filter(year_from: int | None, year_to: int | None, work_type: str | None) -> str:
    parts = []
    if year_from and year_to:
        parts.append(f"publication_year:{year_from}-{year_to}")
    elif year_from:
        parts.append(f"publication_year:>{year_from - 1}")
    elif year_to:
        parts.append(f"publication_year:<{year_to + 1}")
    if work_type:
        parts.append(f"type:{work_type}")
    return ",".join(parts)


class OpenAlex:
    def __init__(self, api_key: str, http: httpx.Client, sleep=time.sleep):
        self._api_key = api_key
        self._http = http
        self._sleep = sleep

    def search(
        self,
        db: Connection,
        query: str,
        *,
        year_from: int | None = None,
        year_to: int | None = None,
        work_type: str | None = None,
        page: int = 1,
    ) -> SearchPage:
        """One page of PER_PAGE results."""
        params = {"search": query, "per_page": str(PER_PAGE), "page": str(page), "select": _FIELDS}
        if filters := search_filter(year_from, year_to, work_type):
            params["filter"] = filters

        def clean(body: dict[str, Any]) -> dict[str, Any]:
            works = [w for raw in body.get("results", []) if (w := to_work(raw))]
            return SearchPage(count=body["meta"]["count"], works=works).model_dump()

        return SearchPage(**self._get(db, "/works", params, SEARCH_MAX_AGE, clean))

    def work(self, db: Connection, identifier: Identifier) -> Work:
        """One paper by its OpenAlex ID, DOI or arXiv ID. Free."""

        def clean(body: dict[str, Any]) -> dict[str, Any]:
            work = to_work(body)
            if work is None:
                raise OpenAlexError(
                    422, "This paper has no title in OpenAlex, so it can't be added."
                )
            return work.model_dump()

        path = "/works/" + quote(identifier.openalex_key, safe=":/")
        try:
            work = Work(**self._get(db, path, {"select": _FIELDS}, WORK_MAX_AGE, clean))
        except OpenAlexError as error:
            if error.status == 404:
                names = {"doi": "DOI", "arxiv": "arXiv ID", "openalex": "OpenAlex ID"}
                raise OpenAlexError(
                    404,
                    f"OpenAlex has no paper with the {names[identifier.kind]} {identifier.value}.",
                ) from None
            raise
        # OpenAlex may return another version of the paper (such as the conference
        # version for an arXiv ID). Keep the ID the user gave when the record has none.
        if identifier.kind == "arxiv" and work.arxiv_id is None:
            work.arxiv_id = identifier.value
        if identifier.kind == "doi" and work.doi is None:
            work.doi = identifier.value
        return work

    def works_by_ids(self, db: Connection, identifiers: Iterable[Identifier]) -> list[Work]:
        """Many papers at once: 100 per request, $0.0001 each. Unknown IDs are left out."""
        identifiers = list(identifiers)
        filters = {"openalex": "ids.openalex", "doi": "doi", "arxiv": "ids.arxiv"}
        works: list[Work] = []
        for kind, name in filters.items():
            # A comma or | inside an ID would break the filter; look those up one by one.
            values = sorted({i.value for i in identifiers if i.kind == kind})
            single = [v for v in values if "," in v or "|" in v]
            batched = [v for v in values if v not in single]
            for start in range(0, len(batched), PER_PAGE):
                chunk = batched[start : start + PER_PAGE]
                params = {
                    "filter": f"{name}:{'|'.join(chunk)}",
                    "per_page": str(PER_PAGE),
                    "select": _FIELDS,
                }

                def clean(body: dict[str, Any]) -> dict[str, Any]:
                    return {"works": [w.model_dump() for r in body["results"] if (w := to_work(r))]}

                found = self._get(db, "/works", params, WORK_MAX_AGE, clean)
                works += [Work(**w) for w in found["works"]]
            for value in single:
                try:
                    works.append(self.work(db, Identifier(kind, value)))  # type: ignore[arg-type]
                except OpenAlexError as error:
                    if error.status != 404:
                        raise
        return works

    def _get(self, db: Connection, path: str, params: dict[str, str], max_age: timedelta, clean):
        # The cache key is the request without the API key.
        request = f"{path}?{urlencode(sorted(params.items()))}"
        row = db.execute(
            "select response from openalex_cache where request = %s and fetched_at > now() - %s",
            [request, max_age],
        ).fetchone()
        if row:
            return row["response"]

        # Only the cleaned result is saved: OpenAlex's full answer is about 10 times bigger.
        response = clean(self._fetch(path, params))
        db.execute(
            """insert into openalex_cache (request, response) values (%s, %s)
               on conflict (request)
               do update set response = excluded.response, fetched_at = now()""",
            [request, Jsonb(response)],
        )
        db.execute("delete from openalex_cache where fetched_at < now() - %s", [CACHE_KEEP])
        return response

    def _fetch(self, path: str, params: dict[str, str]) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self._api_key}"}
        for attempt in range(1, _ATTEMPTS + 1):
            last = attempt == _ATTEMPTS
            try:
                response = self._http.get(BASE_URL + path, params=params, headers=headers)
            except httpx.HTTPError:
                if last:
                    break
                self._sleep(attempt)
                continue

            if response.status_code == 200:
                return response.json()
            if response.status_code == 404:
                raise OpenAlexError(404, "OpenAlex has no paper with that ID.")
            if response.status_code == 429:
                if _reason(response) == "daily_budget":
                    raise OpenAlexError(
                        503, "Today's free search allowance is used up. Please try again tomorrow."
                    )
                # Too many requests per second: wait as told, then try again.
                if last:
                    break
                self._sleep(_retry_after(response, attempt))
                continue
            if response.status_code >= 500:
                if last:
                    break
                self._sleep(attempt)
                continue
            # Anything else (such as 400 or 401) is our mistake, not the user's:
            # say so instead of hiding it. The status is in the server log.
            raise RuntimeError(f"OpenAlex answered {response.status_code} for {path}")

        raise OpenAlexError(502, "OpenAlex isn't answering. Please try again in a minute.")


def _reason(response: httpx.Response) -> str | None:
    try:
        body = response.json()
    except ValueError:
        return None
    return body.get("reason") if isinstance(body, dict) else None


def _retry_after(response: httpx.Response, attempt: int) -> float:
    try:
        seconds = float(response.headers.get("Retry-After", attempt))
    except ValueError:
        seconds = attempt
    return min(max(seconds, 0.5), 5)
