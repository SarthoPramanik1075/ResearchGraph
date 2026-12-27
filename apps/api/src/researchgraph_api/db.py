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
        kwargs={"row_factory": dict_row, "prepare_threshold": None},
        # Connections are opened when needed, so the API starts even if the
        # database is paused, and /health can say so.
        open=False,
    )


@contextmanager
def transaction(pool: ConnectionPool[Connection[DictRow]]) -> Iterator[Connection[DictRow]]:
    """Everything inside is saved together, or not at all if there is an error."""
    with pool.connection() as connection, connection.transaction():
        yield connection
