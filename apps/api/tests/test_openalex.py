"""The OpenAlex helper: cleaning up records, saving answers, and handling errors."""

import httpx
import psycopg
import pytest
from psycopg.rows import dict_row
from researchgraph_api.identifiers import Identifier
from researchgraph_api.openalex import OpenAlex, OpenAlexError, search_filter, to_work

from .helpers import FakeOpenAlexServer, sample_search, sample_work


@pytest.fixture
def conn(database_url):
    with psycopg.connect(database_url, row_factory=dict_row) as connection:
        connection.execute("delete from openalex_cache")
        yield connection
        connection.rollback()


@pytest.fixture
def server():
    return FakeOpenAlexServer()


@pytest.fixture
def client(server):
    return OpenAlex("secret-test-key", server.client(), sleep=lambda _: None)


def test_a_record_is_cleaned_up():
    work = to_work(sample_work())
    assert work is not None
    assert work.openalex_id == "W2949650786"
    assert work.title == "Deep Residual Learning for Image Recognition"
    assert work.doi == "10.48550/arxiv.1512.03385"
    assert work.arxiv_id == "1512.03385"
    assert work.authors[:2] == ["Kaiming He", "Xiangyu Zhang"]
    assert work.year == 2015
    assert work.abstract and work.abstract.startswith("Deeper neural networks")


def test_arxiv_ids_lose_their_version_and_can_come_from_the_doi():
    raw = sample_work() | {"ids": {"arxiv": "https://arxiv.org/abs/1706.03762v7"}}
    assert to_work(raw).arxiv_id == "1706.03762"
    raw = sample_work() | {"ids": {}, "doi": "https://doi.org/10.48550/ARXIV.2010.11929"}
    assert to_work(raw).arxiv_id == "2010.11929"
    raw = sample_work() | {"ids": {}, "doi": "https://doi.org/10.1109/CVPR.2016.90"}
    assert to_work(raw).arxiv_id is None
    assert to_work(raw).doi == "10.1109/cvpr.2016.90"


def test_a_record_without_title_is_skipped():
    assert to_work(sample_work() | {"display_name": None}) is None


def test_the_abstract_is_put_back_in_order():
    raw = sample_work() | {"abstract_inverted_index": {"world": [1], "hello": [0], "again": [2]}}
    assert to_work(raw).abstract == "hello world again"
    assert to_work(sample_work() | {"abstract_inverted_index": None}).abstract is None


def test_filters():
    assert search_filter(2015, 2016, "preprint") == "publication_year:2015-2016,type:preprint"
    assert search_filter(2015, None, None) == "publication_year:>2014"
    assert search_filter(None, 2016, None) == "publication_year:<2017"
    assert search_filter(None, None, None) == ""


def test_a_search_is_paid_for_only_once(client, server, conn):
    first = client.search(conn, "deep residual learning", year_from=2015, year_to=2016)
    second = client.search(conn, "deep residual learning", year_from=2015, year_to=2016)
    assert first == second
    assert first.count == sample_search()["meta"]["count"]
    assert len(server.calls) == 1
    params = server.calls[0].url.params
    assert params["per_page"] == "100"
    assert params["filter"] == "publication_year:2015-2016"


def test_the_key_is_sent_in_a_header_and_never_saved(client, server, conn):
    client.search(conn, "transformers")
    assert server.calls[0].headers["authorization"] == "Bearer secret-test-key"
    assert "secret-test-key" not in str(server.calls[0].url)
    saved = conn.execute("select request, response::text as body from openalex_cache").fetchall()
    assert saved and all("secret-test-key" not in r["request"] + r["body"] for r in saved)


def test_too_fast_is_retried(client, server, conn):
    too_fast = httpx.Response(
        429, json={"reason": "requests_per_second"}, headers={"Retry-After": "1"}
    )
    replies = iter([too_fast])
    server.reply = lambda request: next(replies, None) or httpx.Response(200, json=sample_search())
    assert client.search(conn, "transformers").count > 0
    assert len(server.calls) == 2


def test_the_daily_allowance_gives_a_clear_message(client, server, conn):
    server.reply = lambda request: httpx.Response(429, json={"reason": "daily_budget"})
    with pytest.raises(OpenAlexError) as error:
        client.search(conn, "transformers")
    assert error.value.status == 503
    assert "tomorrow" in error.value.message
    assert len(server.calls) == 1


def test_openalex_being_down_is_retried_then_explained(client, server, conn):
    server.reply = lambda request: httpx.Response(503)
    with pytest.raises(OpenAlexError) as error:
        client.search(conn, "transformers")
    assert error.value.status == 502
    assert len(server.calls) == 3


def test_a_network_failure_is_explained(client, server, conn):
    def fail(request):
        raise httpx.ConnectError("no network")

    server.reply = fail
    with pytest.raises(OpenAlexError) as error:
        client.search(conn, "transformers")
    assert error.value.status == 502


def test_our_own_mistakes_are_not_hidden(client, server, conn):
    server.reply = lambda request: httpx.Response(400, json={"error": "bad filter"})
    with pytest.raises(RuntimeError):
        client.search(conn, "transformers")


RESNET = Identifier("openalex", "W2949650786")


def test_one_paper_by_id(client, server, conn):
    server.reply = lambda request: httpx.Response(200, json=sample_work())
    assert client.work(conn, RESNET).title.startswith("Deep Residual")
    assert server.calls[0].url.path == "/works/W2949650786"
    client.work(conn, RESNET)
    assert len(server.calls) == 1


def test_one_paper_by_doi_and_arxiv_id(client, server, conn):
    server.reply = lambda request: httpx.Response(200, json=sample_work())
    client.work(conn, Identifier("doi", "10.1109/cvpr.2016.90"))
    client.work(conn, Identifier("arxiv", "hep-th/9711200"))
    assert [c.url.path for c in server.calls] == [
        "/works/doi:10.1109/cvpr.2016.90",
        "/works/arxiv:hep-th/9711200",
    ]


def test_the_id_the_user_gave_is_kept_when_openalex_has_none(client, server, conn):
    conference = sample_work() | {"ids": {}, "doi": "https://doi.org/10.1109/cvpr.2016.90"}
    server.reply = lambda request: httpx.Response(200, json=conference)
    work = client.work(conn, Identifier("arxiv", "1512.03385"))
    assert work.arxiv_id == "1512.03385"
    assert work.doi == "10.1109/cvpr.2016.90"


def test_an_unknown_id_names_what_was_looked_for(client, server, conn):
    server.reply = lambda request: httpx.Response(404)
    with pytest.raises(OpenAlexError) as error:
        client.work(conn, Identifier("doi", "10.9999/nothing"))
    assert error.value.status == 404
    assert error.value.message == "OpenAlex has no paper with the DOI 10.9999/nothing."
