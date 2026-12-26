import os
from pathlib import Path
from uuid import uuid4

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient
from researchgraph_api.auth import Authenticator
from researchgraph_api.config import Settings
from researchgraph_api.main import create_app
from researchgraph_api.openalex import OpenAlex
from researchgraph_api.storage import Storage

from .helpers import (
    INVITED,
    SUPABASE_URL,
    FakeKeys,
    FakeOpenAlexServer,
    FakeStorageServer,
    headers_for,
    sample_work,
)

ROOT = Path(__file__).parents[3]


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


@pytest.fixture(scope="session")
def fake_openalex_server():
    return FakeOpenAlexServer()


@pytest.fixture
def openalex(fake_openalex_server, database_url):
    """The fake OpenAlex, reset, with an empty cache, for one test."""
    fake_openalex_server.reset()
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute("delete from openalex_cache")
    return fake_openalex_server


@pytest.fixture(scope="session")
def fake_storage_server():
    return FakeStorageServer()


@pytest.fixture
def storage(fake_storage_server):
    """The fake Supabase Storage, emptied, for one test."""
    fake_storage_server.reset()
    return fake_storage_server


@pytest.fixture(scope="session")
def api(database_url, fake_openalex_server, fake_storage_server):
    """The API with a real test database. Each test uses its own new users."""
    settings = Settings(SUPABASE_URL, database_url, frozenset({INVITED}), "test-key")
    openalex = OpenAlex("test-key", fake_openalex_server.client(), sleep=lambda _: None)
    storage = Storage(SUPABASE_URL, "secret-test-key", fake_storage_server.client())
    app = create_app(settings, Authenticator(settings, FakeKeys()), openalex, storage)
    with TestClient(app) as client:
        yield client


@pytest.fixture
def new_user(database_url):
    """Creates a user and returns the headers to call the API as them."""

    def create():
        user_id = uuid4()
        with psycopg.connect(database_url, autocommit=True) as connection:
            connection.execute("insert into auth.users (id) values (%s)", [user_id])
        return headers_for(user_id)

    return create


@pytest.fixture
def knows_resnet(openalex):
    """OpenAlex answers every request with the ResNet paper."""
    openalex.reply = lambda request: httpx.Response(200, json=sample_work())
    return openalex
