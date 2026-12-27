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


class FakeWeb:
    """Other sites, for free copies: url -> PDF bytes. A missing url is a site that's down."""

    def __init__(self):
        self.files: dict[str, bytes] = {}

    def handle(self, request: httpx.Request) -> httpx.Response:
        data = self.files.get(str(request.url))
        if data is None:
            raise httpx.ConnectError("down", request=request)
        return httpx.Response(200, content=data)


@pytest.fixture(scope="session")
def fake_web_server():
    return FakeWeb()


@pytest.fixture
def web(fake_web_server):
    fake_web_server.files.clear()
    return fake_web_server


@pytest.fixture(scope="session")
def api(database_url, fake_openalex_server, fake_storage_server, fake_web_server):
    """The API with a real test database. Each test uses its own new users."""
    settings = Settings(SUPABASE_URL, database_url, frozenset({INVITED}), "test-key")
    openalex = OpenAlex("test-key", fake_openalex_server.client(), sleep=lambda _: None)
    storage = Storage(SUPABASE_URL, "secret-test-key", fake_storage_server.client())
    web = httpx.Client(transport=httpx.MockTransport(fake_web_server.handle))
    app = create_app(settings, Authenticator(settings, FakeKeys()), openalex, storage, web)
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
