"""Putting papers in line for the background worker (Phase 2).

The queue is pgmq, inside our Postgres. Marking a paper "queued" and adding its job
happen in the caller's transaction, so one never happens without the other.
"""

from uuid import UUID

from psycopg import Connection
from psycopg.types.json import Jsonb

QUEUE = "papers"

# The worker writes a heartbeat every 30 seconds; after 2 minutes without one we
# say processing is paused.
WORKER_TIMEOUT = "2 minutes"


def send_job(db: Connection, paper_id: UUID) -> None:
    """Adds a job for this paper. The worker reads the paper's current state, so a
    job only says which paper to look at."""
    db.execute("select pgmq.send(%s, %s)", [QUEUE, Jsonb({"paper_id": str(paper_id)})])


def queue_paper(db: Connection, paper_id: UUID) -> None:
    """Marks the paper Queued and adds a job, unless a job is already waiting."""
    row = db.execute("select status from papers where id = %s for update", [paper_id]).fetchone()
    if row is None:
        return
    db.execute(
        """update papers set status = 'queued', status_reason = null, status_changed_at = now()
           where id = %s""",
        [paper_id],
    )
    if row["status"] != "queued":
        send_job(db, paper_id)
