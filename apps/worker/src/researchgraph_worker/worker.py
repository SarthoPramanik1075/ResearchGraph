"""The worker loop: take jobs, write a heartbeat, survive sleep and network drops.

Run it with:  uv run --env-file .env python -m researchgraph_worker
"""

import logging
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial

import httpx
import psycopg

from .free_pdfs import FreePdfFinder
from .jobs import Downloads, Finds, Job, LostDatabase, put_back, work_once
from .storage import Storage

# Idle polling: often enough to feel quick, rare enough to cost nothing.
POLL_SECONDS = 5
HEARTBEAT_SECONDS = 30
# After a lost connection: wait 5 s, then 10, 20, 40, at most 60 between tries.
RECONNECT_FIRST = 5
RECONNECT_MAX = 60
APPLICATION_NAME = "researchgraph-worker"

log = logging.getLogger(__name__)


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class WorkerSettings:
    database_url: str
    supabase_url: str
    supabase_secret_key: str


def load_settings() -> WorkerSettings:
    def required(name: str) -> str:
        value = os.environ.get(name, "").strip()
        if not value:
            raise ConfigError(f"{name} is not set. Add it to .env (see .env.example).")
        return value

    return WorkerSettings(
        required("DATABASE_URL"), required("SUPABASE_URL"), required("SUPABASE_SECRET_KEY")
    )


def connect(database_url: str) -> psycopg.Connection:
    connection = psycopg.connect(
        database_url,
        autocommit=True,
        connect_timeout=10,
        application_name=APPLICATION_NAME,
        # Notice a connection that died while the Mac slept, instead of waiting forever,
        # but allow about 3 minutes of silence first: on a slow, unstable network a
        # connection often survives a stall that shorter limits would end.
        keepalives=1,
        keepalives_idle=60,
        keepalives_interval=20,
        keepalives_count=6,
    )
    connection.execute("set statement_timeout = '60s'")
    return connection


def beat(db: psycopg.Connection) -> None:
    db.execute(
        """insert into worker_heartbeat (id, last_seen) values (1, now())
           on conflict (id) do update set last_seen = now()"""
    )


def run(
    database_url: str,
    storage: Downloads,
    finder: Finds | None,
    stop: threading.Event,
    poll: float = POLL_SECONDS,
    heartbeat: float = HEARTBEAT_SECONDS,
    reconnect_first: float = RECONNECT_FIRST,
    work: Callable[..., bool] = work_once,
) -> None:
    """Runs until stop is set. The job in hand is always finished first."""
    wait = reconnect_first
    lost: Job | None = None
    while not stop.is_set():
        try:
            with connect(database_url) as db:
                log.info("Connected to the database. Waiting for papers.")
                if lost is not None:
                    put_back(db, lost)
                    lost = None
                wait = reconnect_first
                last_beat = float("-inf")
                while not stop.is_set():
                    if time.monotonic() - last_beat >= heartbeat:
                        beat(db)
                        last_beat = time.monotonic()
                    if not work(db, storage, finder):
                        stop.wait(poll)
        except LostDatabase as error:
            lost = error.job
            log.warning(
                "Lost the database during job %s (%s). Trying again in %.0f s.",
                lost.msg_id,
                _first_line(error.__cause__ or error),
                wait,
            )
            stop.wait(wait)
            wait = min(wait * 2, RECONNECT_MAX)
        except psycopg.OperationalError as error:
            log.warning("Lost the database (%s). Trying again in %.0f s.", _first_line(error), wait)
            stop.wait(wait)
            wait = min(wait * 2, RECONNECT_MAX)
    log.info("Stopped.")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    # httpx logs every request with its full address (user IDs in storage paths): too noisy.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    settings = load_settings()
    stop = threading.Event()

    import signal

    def ask_to_stop(signum, _frame):
        if stop.is_set():
            raise KeyboardInterrupt  # a second Ctrl-C stops at once
        log.info("Stopping after the current paper. Press Ctrl-C again to stop now.")
        stop.set()

    signal.signal(signal.SIGINT, ask_to_stop)
    signal.signal(signal.SIGTERM, ask_to_stop)
    with httpx.Client(timeout=60) as http, httpx.Client(timeout=30) as web:
        storage = Storage(settings.supabase_url, settings.supabase_secret_key, http)
        ai = _ai_client()
        work = partial(work_once, ai=ai) if ai is not None else work_once
        run(settings.database_url, storage, FreePdfFinder(web), stop, work=work)


def _ai_client():
    """The AI is used only when its key is set; without it papers are read, not extracted."""
    if not os.environ.get("GEMINI_API_KEY", "").strip():
        log.warning("GEMINI_API_KEY is not set: papers are read but not extracted.")
        return None
    from .llm.gemini_client import GeminiClient

    log.info("Extraction is on.")
    return GeminiClient()


def _first_line(error: Exception) -> str:
    return str(error).strip().splitlines()[0] if str(error).strip() else type(error).__name__
