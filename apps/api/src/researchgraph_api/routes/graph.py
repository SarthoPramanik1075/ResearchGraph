"""Phase 5: the project graph, and merging names. See docs/PLAN_PHASE5.md.

Papers are linked to the models, datasets and metrics they use. Each written name belongs to
an entity through its key ("ResNet-50" = "resnet 50"); the user merges entities that are the
same thing. The edges are rebuilt from the extracted items whenever the graph is read, so
corrections show at once; entities and aliases are kept, so merges stay.
"""

import itertools
from collections import defaultdict
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from psycopg import Connection
from pydantic import BaseModel, ConfigDict

from researchgraph_api.deps import CurrentUser, Database
from researchgraph_api.names import key, why_same
from researchgraph_api.routes.papers import check_owner

router = APIRouter(tags=["graph"])

# Extracted fields that hold names, and the entity type each gives.
TYPES = {"models": "model", "datasets": "dataset", "metrics": "metric"}
# The best evidence first: an edge shows the best of its items.
EVIDENCE_ORDER = ("verified", "found_in_table", "unverified")
ENTITY_NOT_FOUND = "This name doesn't exist in this project."
NOT_SAME_TYPE = "Only names of the same kind can be merged."


class Node(BaseModel):
    id: UUID
    kind: Literal["paper", "model", "dataset", "metric"]
    label: str
    # For entities: how many papers use it. For papers: how many entities they use.
    degree: int
    year: int | None = None


class Edge(BaseModel):
    paper_id: UUID
    entity_id: UUID
    # The best evidence among the paper's items for this entity.
    evidence: str


class Graph(BaseModel):
    nodes: list[Node]
    edges: list[Edge]
    # Papers with extracted items but no names, so they aren't drawn.
    papers_without_names: int
    pending_merges: int


class EntityItem(BaseModel):
    id: UUID
    value: str
    quote: str | None
    page: int | None
    evidence: str


class EntityPaper(BaseModel):
    id: UUID
    title: str
    year: int | None
    items: list[EntityItem]


class Entity(BaseModel):
    id: UUID
    type: str
    name: str
    aliases: list[str]
    papers: list[EntityPaper]


class SuggestionSide(BaseModel):
    id: UUID
    name: str
    papers: int


class Suggestion(BaseModel):
    type: str
    # 'abbreviation', 'initials' or 'variant'
    reason: str
    a: SuggestionSide
    b: SuggestionSide


class Pair(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # Merging: b joins a, and a's name stays.
    a: UUID
    b: UUID


class NewName(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str


# --- building ---------------------------------------------------------------------------


def rebuild(db: Connection, project_id: UUID) -> None:
    """Links every name item of the project to its entity, making entities for new names."""
    # One rebuild at a time per project, so two can't create the same alias.
    db.execute("select pg_advisory_xact_lock(hashtextextended(%s, 1))", [str(project_id)])
    aliases = {
        (row["type"], row["key"]): row["entity_id"]
        for row in db.execute(
            "select type, key, entity_id from entity_aliases where project_id = %s",
            [project_id],
        ).fetchall()
    }
    items = db.execute(
        """select i.id, i.paper_id, i.field, i.value from extracted_items i
           join papers p on p.id = i.paper_id
           where p.project_id = %s and not i.hidden and i.field = any(%s)""",
        [project_id, list(TYPES)],
    ).fetchall()
    db.execute("delete from edges where project_id = %s", [project_id])
    edges = []
    for item in items:
        kind, name_key = TYPES[item["field"]], key(item["value"])
        if not name_key:
            continue
        entity = aliases.get((kind, name_key))
        if entity is None:
            entity = db.execute(
                "insert into entities (project_id, type, name) values (%s, %s, %s) returning id",
                [project_id, kind, item["value"]],
            ).fetchone()["id"]
            db.execute(
                """insert into entity_aliases (entity_id, project_id, type, name, key)
                   values (%s, %s, %s, %s, %s)""",
                [entity, project_id, kind, item["value"], name_key],
            )
            aliases[(kind, name_key)] = entity
        edges.append((project_id, item["paper_id"], entity, item["id"]))
    if edges:
        with db.cursor() as cursor:
            cursor.executemany(
                """insert into edges (project_id, paper_id, entity_id, evidence_id)
                   values (%s, %s, %s, %s)""",
                edges,
            )


def suggestions(db: Connection, project_id: UUID) -> list[Suggestion]:
    """Pairs of entities that may be one thing, unless the user said they are not."""
    rows = db.execute(
        """select e.id, e.type, e.name, a.name as alias, a.key,
                  (select count(distinct g.paper_id) from edges g where g.entity_id = e.id)
                    as papers
           from entities e join entity_aliases a on a.entity_id = e.id
           where e.project_id = %s
             and exists (select 1 from edges g where g.entity_id = e.id)""",
        [project_id],
    ).fetchall()
    rejected = {
        (r["type"], r["key_a"], r["key_b"])
        for r in db.execute(
            "select type, key_a, key_b from merge_rejections where project_id = %s",
            [project_id],
        ).fetchall()
    }
    entities: dict[UUID, dict] = {}
    for row in rows:
        entity = entities.setdefault(
            row["id"],
            {"type": row["type"], "name": row["name"], "papers": row["papers"], "aliases": []},
        )
        entity["aliases"].append((row["alias"], row["key"]))

    by_type: dict[str, list[UUID]] = defaultdict(list)
    for entity_id, entity in entities.items():
        by_type[entity["type"]].append(entity_id)

    found = []
    for kind, ids in by_type.items():
        for first, second in itertools.combinations(sorted(ids, key=str), 2):
            a, b = entities[first], entities[second]
            pairs = [(x, y) for x in a["aliases"] for y in b["aliases"]]
            if any((kind, *sorted((x[1], y[1]))) in rejected for x, y in pairs):
                continue
            reason = next((r for x, y in pairs if (r := why_same(x[0], y[0])) is not None), None)
            if reason is None:
                continue
            # The name used by more papers is offered as the one to keep.
            if b["papers"] > a["papers"]:
                first, second, a, b = second, first, b, a
            found.append(
                Suggestion(
                    type=kind,
                    reason=reason,
                    a=SuggestionSide(id=first, name=a["name"], papers=a["papers"]),
                    b=SuggestionSide(id=second, name=b["name"], papers=b["papers"]),
                )
            )
    return sorted(found, key=lambda s: (s.type, s.a.name.casefold(), s.b.name.casefold()))


# --- reading ----------------------------------------------------------------------------


@router.get("/projects/{project_id}/graph")
def graph(project_id: UUID, user: CurrentUser, db: Database) -> Graph:
    check_owner(db, project_id, user.id)
    rebuild(db, project_id)
    return read_graph(db, project_id)


def read_graph(db: Connection, project_id: UUID) -> Graph:
    """The graph as last built. The caller checks who may see it."""
    edge_rows = db.execute(
        """select g.paper_id, g.entity_id, array_agg(i.evidence) as evidence
           from edges g join extracted_items i on i.id = g.evidence_id
           where g.project_id = %s group by g.paper_id, g.entity_id""",
        [project_id],
    ).fetchall()
    edges = [
        Edge(
            paper_id=row["paper_id"],
            entity_id=row["entity_id"],
            evidence=min(row["evidence"], key=EVIDENCE_ORDER.index),
        )
        for row in edge_rows
    ]
    paper_degree: dict[UUID, int] = defaultdict(int)
    entity_degree: dict[UUID, int] = defaultdict(int)
    for edge in edges:
        paper_degree[edge.paper_id] += 1
        entity_degree[edge.entity_id] += 1

    nodes = [
        Node(id=row["id"], kind="paper", label=row["title"], year=row["year"],
             degree=paper_degree[row["id"]])
        for row in db.execute(
            "select id, title, year from papers where id = any(%s) order by created_at",
            [list(paper_degree)],
        ).fetchall()
    ]  # fmt: skip
    nodes += [
        Node(id=row["id"], kind=row["type"], label=row["name"], degree=entity_degree[row["id"]])
        for row in db.execute(
            "select id, type, name from entities where id = any(%s) order by name",
            [list(entity_degree)],
        ).fetchall()
    ]
    without = db.execute(
        """select count(distinct p.id) as n from papers p
           join extracted_items i on i.paper_id = p.id and not i.hidden
           where p.project_id = %s and not (p.id = any(%s))""",
        [project_id, list(paper_degree)],
    ).fetchone()["n"]
    return Graph(
        nodes=nodes,
        edges=edges,
        papers_without_names=without,
        pending_merges=len(suggestions(db, project_id)),
    )


def _owned_entity(db: Connection, project_id: UUID, entity_id: UUID) -> dict:
    row = db.execute(
        "select id, type, name from entities where id = %s and project_id = %s",
        [entity_id, project_id],
    ).fetchone()
    if row is None:
        raise HTTPException(404, ENTITY_NOT_FOUND)
    return row


@router.get("/projects/{project_id}/entities/{entity_id}")
def entity(project_id: UUID, entity_id: UUID, user: CurrentUser, db: Database) -> Entity:
    check_owner(db, project_id, user.id)
    return read_entity(db, project_id, entity_id)


def read_entity(db: Connection, project_id: UUID, entity_id: UUID) -> Entity:
    """A name, its spellings and its papers. The caller checks who may see the project."""
    row = _owned_entity(db, project_id, entity_id)
    aliases = [
        r["name"]
        for r in db.execute(
            "select name from entity_aliases where entity_id = %s order by name", [entity_id]
        ).fetchall()
    ]
    papers: dict[UUID, EntityPaper] = {}
    for r in db.execute(
        """select p.id as paper_id, p.title, p.year, i.id, i.value, i.quote, i.page, i.evidence
           from edges g join papers p on p.id = g.paper_id
           join extracted_items i on i.id = g.evidence_id
           where g.entity_id = %s order by p.created_at, i.position""",
        [entity_id],
    ).fetchall():
        paper = papers.setdefault(
            r["paper_id"],
            EntityPaper(id=r["paper_id"], title=r["title"], year=r["year"], items=[]),
        )
        paper.items.append(
            EntityItem(id=r["id"], value=r["value"], quote=r["quote"], page=r["page"],
                       evidence=r["evidence"])
        )  # fmt: skip
    return Entity(
        id=row["id"], type=row["type"], name=row["name"], aliases=aliases,
        papers=list(papers.values()),
    )  # fmt: skip


@router.get("/projects/{project_id}/merge-suggestions")
def merge_suggestions(project_id: UUID, user: CurrentUser, db: Database) -> list[Suggestion]:
    check_owner(db, project_id, user.id)
    rebuild(db, project_id)
    return suggestions(db, project_id)


# --- changing ---------------------------------------------------------------------------


def _pair(db: Connection, project_id: UUID, pair: Pair) -> tuple[dict, dict]:
    if pair.a == pair.b:
        raise HTTPException(422, "Choose two different names.")
    a = _owned_entity(db, project_id, pair.a)
    b = _owned_entity(db, project_id, pair.b)
    if a["type"] != b["type"]:
        raise HTTPException(422, NOT_SAME_TYPE)
    return a, b


@router.post("/projects/{project_id}/merges", status_code=204)
def merge(project_id: UUID, pair: Pair, user: CurrentUser, db: Database) -> None:
    """b becomes part of a: its spellings and papers move to a, and a keeps its name."""
    check_owner(db, project_id, user.id)
    a, b = _pair(db, project_id, pair)
    db.execute("update entity_aliases set entity_id = %s where entity_id = %s", [a["id"], b["id"]])
    db.execute("update edges set entity_id = %s where entity_id = %s", [a["id"], b["id"]])
    db.execute("delete from entities where id = %s", [b["id"]])


@router.post("/projects/{project_id}/merge-rejections", status_code=204)
def reject(project_id: UUID, pair: Pair, user: CurrentUser, db: Database) -> None:
    """ "Not the same": never suggested again, whatever else is merged later."""
    check_owner(db, project_id, user.id)
    a, b = _pair(db, project_id, pair)
    keys = {
        entity_id: [
            r["key"]
            for r in db.execute(
                "select key from entity_aliases where entity_id = %s", [entity_id]
            ).fetchall()
        ]
        for entity_id in (a["id"], b["id"])
    }
    for x, y in itertools.product(keys[a["id"]], keys[b["id"]]):
        db.execute(
            """insert into merge_rejections (project_id, type, key_a, key_b)
               values (%s, %s, %s, %s) on conflict do nothing""",
            [project_id, a["type"], *sorted((x, y))],
        )


@router.patch("/projects/{project_id}/entities/{entity_id}")
def rename(
    project_id: UUID, entity_id: UUID, new: NewName, user: CurrentUser, db: Database
) -> Entity:
    """The name shown: one of the ways the papers write it."""
    check_owner(db, project_id, user.id)
    _owned_entity(db, project_id, entity_id)
    found = db.execute(
        "select name from entity_aliases where entity_id = %s and name = %s",
        [entity_id, new.name],
    ).fetchone()
    if found is None:
        raise HTTPException(422, "Choose one of the ways the papers write this name.")
    db.execute("update entities set name = %s where id = %s", [new.name, entity_id])
    return entity(project_id, entity_id, user, db)
