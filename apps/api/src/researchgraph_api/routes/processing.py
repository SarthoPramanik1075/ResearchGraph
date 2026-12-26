"""Background processing: is the worker on, and asking for a paper to be read again."""

import logging
from uuid import UUID

from fastapi import APIRouter, Request
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from researchgraph_api.deps import CurrentUser, Database
from researchgraph_api.identifiers import Identifier
from researchgraph_api.openalex import OpenAlexError
from researchgraph_api.processing import WORKER_TIMEOUT, queue_paper
from researchgraph_api.routes.papers import COLUMNS, Paper, owned_paper, touch

router = APIRouter(tags=["processing"])
log = logging.getLogger(__name__)


class Processing(BaseModel):
    # False when the worker hasn't reported for 2 minutes, for example because the
    # computer it runs on is asleep.
    worker_online: bool
    # This user's papers that are waiting or being read.
    waiting: int


@router.get("/processing")
def processing(user: CurrentUser, db: Database) -> Processing:
    row = db.execute(
        f"""select
              exists (select 1 from worker_heartbeat
                      where last_seen > now() - interval '{WORKER_TIMEOUT}') as worker_online,
              (select count(*) from papers p join projects pr on pr.id = p.project_id
               where pr.owner_id = %s
                 and p.status in ('queued', 'fetching', 'reading')) as waiting""",
        [user.id],
    ).fetchone()
    assert row is not None
    return Processing(worker_online=row["worker_online"], waiting=row["waiting"])


@router.post("/papers/{paper_id}/process")
def process_paper(paper_id: UUID, request: Request, user: CurrentUser, db: Database) -> Paper:
    """Retry, Read again, or Find free PDF: the paper goes back in line."""
    project_id = owned_paper(db, paper_id, user.id)
    _refresh_free_copies(db, request, paper_id)
    queue_paper(db, paper_id)
    touch(db, project_id)
    row = db.execute(f"select {COLUMNS} from papers where id = %s", [paper_id]).fetchone()
    assert row is not None
    return Paper(**row)


def _refresh_free_copies(db: Database, request: Request, paper_id: UUID) -> None:
    """Papers added before free PDFs existed have no saved links: ask OpenAlex (a free
    single lookup, cached). If OpenAlex fails, the worker still tries arXiv."""
    row = db.execute(
        """select openalex_id from papers p
           where id = %s and oa_locations = '[]'::jsonb and openalex_id is not null
             and not exists (select 1 from paper_files f where f.paper_id = p.id)""",
        [paper_id],
    ).fetchone()
    if row is None:
        return
    try:
        work = request.app.state.openalex.work(db, Identifier("openalex", row["openalex_id"]))
    except OpenAlexError as error:
        log.warning("No free-copy links for paper %s: %s", paper_id, error.message)
        return
    db.execute(
        "update papers set oa_locations = %s where id = %s",
        [Jsonb(work.oa_locations), paper_id],
    )
