"""The connection to Postgres.

The API connects as a database owner, so row level security does not apply to
it. Every query must therefore check that the data belongs to the user.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from psycopg import Connection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import ConnectionPool


def create_pool(database_url: str) -> ConnectionPool[Connection[DictRow]]:
    return ConnectionPool(
        database_url,
        min_size=1,
        max_size=5,  # Supabase's free plan allows few connections.
        # No prepared statements: Supabase's transaction mode (port 6543) gives each
        # transaction any of its connections, where a statement prepared on another one
        # doesn't exist.
        kwargs={
            "row_factory": dict_row,
            "prepare_threshold": None,
            # A connection that died silently (Wi-Fi dropped, the laptop slept) used to
            # leave requests waiting forever. Give up on connecting after 10 s, and let
            # TCP keepalives notice a dead connection within about a minute.
            "connect_timeout": 10,
            "keepalives": 1,
            "keepalives_idle": 30,
            "keepalives_interval": 10,
            "keepalives_count": 3,
        },
        # Idle connections are closed after 2 minutes rather than 10, so few go stale.
        max_idle=120,
        # Each connection is tested (an empty query) before a request gets it, so one that
        # died while idle is replaced instead of failing the request with an error. It
        # costs one short round trip to the database per request.
        check=ConnectionPool.check_connection,
        # Connections are opened when needed, so the API starts even if the
        # database is paused, and /health can say so.
        open=False,
    )


@contextmanager
def transaction(pool: ConnectionPool[Connection[DictRow]]) -> Iterator[Connection[DictRow]]:
    """Everything inside is saved together, or not at all if there is an error."""
    with pool.connection() as connection, connection.transaction():
        yield connection
