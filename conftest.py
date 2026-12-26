"""Shared by every test folder: the local test database (see scripts/test-db.sh)."""

import os
from pathlib import Path

import psycopg
import pytest

ROOT = Path(__file__).parent


def _test_database_url() -> str:
    """From the environment, or from .env (it holds the local postgres password)."""
    if url := os.environ.get("TEST_DATABASE_URL"):
        return url
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if line.startswith("TEST_DATABASE_URL="):
                return line.split("=", 1)[1].strip()
    return "postgresql://127.0.0.1:5432/researchgraph_test"


TEST_DATABASE_URL = _test_database_url()


@pytest.fixture(scope="session")
def database_url() -> str:
    """An empty database with all migrations applied, once per test run."""
    try:
        connection = psycopg.connect(TEST_DATABASE_URL, autocommit=True, connect_timeout=3)
    except psycopg.OperationalError as error:
        pytest.fail(
            f"The test database is not running. Start it with:\n  scripts/test-db.sh\n({error})",
            pytrace=False,
        )
    with connection:
        connection.execute("drop extension if exists pgmq cascade")
        connection.execute("drop schema if exists public cascade")
        connection.execute("drop schema if exists auth cascade")
        connection.execute("create schema public")
        connection.execute((ROOT / "apps" / "api" / "tests" / "supabase_stub.sql").read_text())
        for migration in sorted((ROOT / "supabase" / "migrations").glob("*.sql")):
            connection.execute(migration.read_text())
    return TEST_DATABASE_URL


@pytest.fixture
def db(database_url):
    """A connection whose changes are undone after each test."""
    with psycopg.connect(database_url) as connection:
        yield connection
        connection.rollback()
