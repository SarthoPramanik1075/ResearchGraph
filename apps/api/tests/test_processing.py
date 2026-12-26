"""Papers go in line for the background worker (Phase 2, Task 1)."""

from uuid import uuid4

import httpx
import psycopg

from .helpers import make_pdf, sample_work
from .test_files import OWN_NOTES, RESNET_PAGE, attach, upload
from .test_projects import create
from .test_search_and_papers import add


def jobs_for(database_url, paper_id):
    """The jobs waiting in the queue for one paper."""
    with psycopg.connect(database_url) as connection:
        return connection.execute(
            "select count(*) from pgmq.q_papers where message->>'paper_id' = %s", [paper_id]
        ).fetchone()[0]


def status_of(api, headers, project_id, paper_id):
    papers = api.get(f"/projects/{project_id}/papers", headers=headers).json()
    return next(p for p in papers if p["id"] == paper_id)


def test_an_added_paper_is_queued_with_one_job(api, new_user, knows_resnet, database_url):
    headers = new_user()
    project = create(api, headers)
    paper = add(api, headers, project["id"]).json()
    assert paper["status"] == "queued"
    assert paper["status_reason"] is None
    assert paper["page_count"] is None and paper["section_count"] is None
    assert jobs_for(database_url, paper["id"]) == 1


def test_uploading_a_pdf_queues_the_paper_once(api, new_user, knows_resnet, storage, database_url):
    headers = new_user()
    project = create(api, headers)
    paper = upload(api, headers, project["id"], RESNET_PAGE).json()["paper"]
    assert paper["status"] == "queued"
    # Adding the paper and storing its file both queue it, but one job is enough.
    assert jobs_for(database_url, paper["id"]) == 1


def test_a_new_pdf_queues_a_paper_that_was_already_read(
    api, new_user, knows_resnet, storage, database_url
):
    headers = new_user()
    project = create(api, headers)
    paper = add(api, headers, project["id"]).json()
    with psycopg.connect(database_url, autocommit=True) as connection:
        # As if the worker had finished with it.
        connection.execute("update papers set status = 'ready' where id = %s", [paper["id"]])
        connection.execute("select pgmq.purge_queue('papers')")
    response = attach(api, headers, paper["id"], OWN_NOTES)
    assert response.json()["status"] == "queued"
    assert jobs_for(database_url, paper["id"]) == 1


def test_removing_the_pdf_takes_the_paper_out_of_line(
    api, new_user, knows_resnet, storage, database_url
):
    headers = new_user()
    project = create(api, headers)
    paper = add(api, headers, project["id"]).json()
    attach(api, headers, paper["id"], OWN_NOTES)
    assert api.delete(f"/papers/{paper['id']}/file", headers=headers).status_code == 204
    assert status_of(api, headers, project["id"], paper["id"])["status"] == "none"


def test_retry_puts_a_failed_paper_back_in_line(api, new_user, knows_resnet, database_url):
    headers = new_user()
    project = create(api, headers)
    paper = add(api, headers, project["id"]).json()
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute(
            "update papers set status = 'failed', status_reason = 'This PDF has no text.'"
            " where id = %s",
            [paper["id"]],
        )
        connection.execute("select pgmq.purge_queue('papers')")
    response = api.post(f"/papers/{paper['id']}/process", headers=headers)
    assert response.status_code == 200
    assert response.json()["status"] == "queued"
    assert response.json()["status_reason"] is None
    assert jobs_for(database_url, paper["id"]) == 1
    # Asking again while it waits adds no second job.
    api.post(f"/papers/{paper['id']}/process", headers=headers)
    assert jobs_for(database_url, paper["id"]) == 1


def test_nobody_can_queue_another_persons_paper(api, new_user, knows_resnet):
    owner, stranger = new_user(), new_user()
    project = create(api, owner)
    paper = add(api, owner, project["id"]).json()
    response = api.post(f"/papers/{paper['id']}/process", headers=stranger)
    assert response.status_code == 404
    assert api.post(f"/papers/{paper['id']}/process").status_code == 401


def test_page_and_section_counts_come_from_the_stored_text(
    api, new_user, knows_resnet, storage, database_url
):
    headers = new_user()
    project = create(api, headers)
    paper = add(api, headers, project["id"]).json()
    # A PDF no other test uses, so nothing else keeps its text alive.
    attach(api, headers, paper["id"], make_pdf(f"Notes for {uuid4()}", title="One-off notes"))
    with psycopg.connect(database_url, autocommit=True) as connection:
        sha = connection.execute(
            "select sha256 from paper_files where paper_id = %s", [paper["id"]]
        ).fetchone()[0]
        connection.execute(
            """insert into paper_texts (sha256, page_count, pages, lines, sections, parser_version)
               values (%s, 3, '[]', '[]', '[{"name": "Introduction"}, {"name": "Method"}]', 't')
               on conflict do nothing""",
            [sha],
        )
        connection.execute("update papers set status = 'ready' where id = %s", [paper["id"]])
    shown = status_of(api, headers, project["id"], paper["id"])
    assert (shown["status"], shown["page_count"], shown["section_count"]) == ("ready", 3, 2)

    # Removing the PDF also removes the text nothing uses any more.
    api.delete(f"/papers/{paper['id']}/file", headers=headers)
    with psycopg.connect(database_url) as connection:
        left = connection.execute(
            "select count(*) from paper_texts where sha256 = %s", [sha]
        ).fetchone()[0]
    assert left == 0


def test_processing_says_whether_the_worker_is_on(api, new_user, knows_resnet, database_url):
    headers = new_user()
    project = create(api, headers)
    add(api, headers, project["id"])
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute("delete from worker_heartbeat")
        off = api.get("/processing", headers=headers).json()
        connection.execute("insert into worker_heartbeat (last_seen) values (now())")
        on = api.get("/processing", headers=headers).json()
        connection.execute("update worker_heartbeat set last_seen = now() - interval '3 minutes'")
        asleep = api.get("/processing", headers=headers).json()
        connection.execute("delete from worker_heartbeat")
    assert off == {"worker_online": False, "waiting": 1}
    assert on["worker_online"] is True
    assert asleep["worker_online"] is False


ARXIV_COPY = {
    "is_oa": True,
    "pdf_url": "https://arxiv.org/pdf/1512.03385",
    "source": {"display_name": "arXiv", "type": "repository"},
    "version": "submittedVersion",
}
PUBLISHER_COPY = {
    "is_oa": True,
    "pdf_url": "https://publisher.example.com/resnet.pdf",
    "source": {"display_name": "Some Journal", "type": "journal"},
    "version": "publishedVersion",
}
PAYWALLED = {"is_oa": False, "pdf_url": "https://paywall.example.com/x.pdf", "source": {}}


def with_locations(*locations):
    return sample_work() | {"locations": list(locations)}


def oa_locations_of(database_url, paper_id):
    with psycopg.connect(database_url) as connection:
        return connection.execute(
            "select oa_locations from papers where id = %s", [paper_id]
        ).fetchone()[0]


def test_adding_a_paper_saves_its_free_copies_repositories_first(
    api, new_user, openalex, database_url
):
    openalex.reply = lambda request: httpx.Response(
        200, json=with_locations(PUBLISHER_COPY, PAYWALLED, ARXIV_COPY, ARXIV_COPY)
    )
    headers = new_user()
    project = create(api, headers)
    paper = add(api, headers, project["id"]).json()
    assert "locations" in openalex.calls[0].url.params["select"]
    assert oa_locations_of(database_url, paper["id"]) == [
        {
            "url": ARXIV_COPY["pdf_url"],
            "kind": "repository",
            "host": "arXiv",
            "version": "submittedVersion",
        },
        {
            "url": PUBLISHER_COPY["pdf_url"],
            "kind": "publisher",
            "host": "Some Journal",
            "version": "publishedVersion",
        },
    ]
    assert paper["pdf_url"] is None


def test_find_free_pdf_gets_links_for_an_older_paper(api, new_user, openalex, database_url):
    openalex.reply = lambda request: httpx.Response(200, json=sample_work())
    headers = new_user()
    project = create(api, headers)
    paper = add(api, headers, project["id"]).json()
    with psycopg.connect(database_url, autocommit=True) as connection:
        # As if added before free PDFs existed, and found to have none.
        connection.execute(
            "update papers set oa_locations = '[]', status = 'none' where id = %s", [paper["id"]]
        )
        connection.execute("delete from openalex_cache")
    openalex.reply = lambda request: httpx.Response(200, json=with_locations(ARXIV_COPY))

    response = api.post(f"/papers/{paper['id']}/process", headers=headers)

    assert response.json()["status"] == "queued"
    assert [loc["url"] for loc in oa_locations_of(database_url, paper["id"])] == [
        ARXIV_COPY["pdf_url"]
    ]


def test_find_free_pdf_still_queues_when_openalex_is_down(api, new_user, openalex, database_url):
    openalex.reply = lambda request: httpx.Response(200, json=sample_work())
    headers = new_user()
    project = create(api, headers)
    paper = add(api, headers, project["id"]).json()
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute("update papers set status = 'none' where id = %s", [paper["id"]])
        connection.execute("delete from openalex_cache")
    openalex.reply = lambda request: httpx.Response(503)
    response = api.post(f"/papers/{paper['id']}/process", headers=headers)
    assert response.json()["status"] == "queued"  # the worker still tries arXiv


def test_a_free_copy_shows_its_link(api, new_user, knows_resnet, database_url):
    headers = new_user()
    project = create(api, headers)
    paper = add(api, headers, project["id"]).json()
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute(
            "insert into paper_files (paper_id, storage_path, source_url, origin, sha256,"
            " size_bytes) values (%s, null, %s, 'open_access', %s, 10)",
            [paper["id"], ARXIV_COPY["pdf_url"], "a" * 64],
        )
    shown = status_of(api, headers, project["id"], paper["id"])
    assert shown["has_pdf"] is True and shown["pdf_url"] == ARXIV_COPY["pdf_url"]
    # It uses none of the user's storage.
    assert api.get("/me/usage", headers=headers).json()["pdf_bytes_used"] == 0
