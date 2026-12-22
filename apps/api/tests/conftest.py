import os
from pathlib import Path

import psycopg
import pytest

ROOT = Path(__file__).parents[3]
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:54329/postgres"
)


@pytest.fixture(scope="session")
def database_url() -> str:
    """An empty database with all migrations applied, once per test run."""
    try:
        connection = psycopg.connect(TEST_DATABASE_URL, autocommit=True, connect_timeout=3)
    except psycopg.OperationalError as error:
        pytest.fail(
            "The test database is not running. Start it with:\n"
            "  docker compose --profile test up -d postgres-test\n"
            f"({error})",
            pytrace=False,
        )
    with connection:
        connection.execute("drop schema if exists public cascade")
        connection.execute("drop schema if exists auth cascade")
        connection.execute("create schema public")
        connection.execute((Path(__file__).parent / "supabase_stub.sql").read_text())
        for migration in sorted((ROOT / "supabase" / "migrations").glob("*.sql")):
            connection.execute(migration.read_text())
    return TEST_DATABASE_URL


@pytest.fixture
def db(database_url):
    """A connection whose changes are undone after each test."""
    with psycopg.connect(database_url) as connection:
        yield connection
        connection.rollback()
