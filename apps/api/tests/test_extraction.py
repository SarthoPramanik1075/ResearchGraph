"""A paper's extracted items and the user's corrections (Phase 3, Task 2)."""

import hashlib
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb

from .test_processing import jobs_for
from .test_projects import create
from .test_search_and_papers import add

PAGE_1 = "We study residual networks for image recognition."
PAGE_2 = "We train ResNet-152 on the ImageNet dataset with standard augmentation."


def read_paper(database_url, paper_id, pages=(PAGE_1, PAGE_2)):
    """As if the worker had read the paper's PDF."""
    sha = hashlib.sha256(f"{paper_id}".encode()).hexdigest()
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute(
            """insert into paper_files (paper_id, storage_path, sha256, size_bytes)
               values (%s, %s, %s, 1)""",
            [paper_id, f"x/{paper_id}.pdf", sha],
        )
        connection.execute(
            """insert into paper_texts (sha256, page_count, pages, lines, parser_version)
               values (%s, %s, %s, '[]', 'test')""",
            [sha, len(pages), Jsonb([{"text": t, "width": 1, "height": 1} for t in pages])],
        )
        connection.execute("update papers set status = 'ready' where id = %s", [paper_id])


def ai_item(database_url, paper_id, field="datasets", value="ImageNet", position=0):
    with psycopg.connect(database_url, autocommit=True) as connection:
        return str(
            connection.execute(
                """insert into extracted_items (paper_id, field, position, value, quote, page,
                                                evidence, origin, ai_value)
                   values (%s, %s, %s, %s, %s, 2, 'verified', 'ai', %s) returning id""",
                [paper_id, field, position, value, PAGE_2, value],
            ).fetchone()[0]
        )


def row(database_url, item_id):
    with psycopg.connect(database_url) as connection:
        return connection.execute(
            "select origin, ai_value, hidden, value from extracted_items where id = %s",
            [item_id],
        ).fetchone()


def new_paper(api, headers, database_url):
    project = create(api, headers)
    paper = add(api, headers, project["id"]).json()
    read_paper(database_url, paper["id"])
    return paper


def test_one_paper_with_its_extraction_state(api, new_user, knows_resnet, database_url):
    headers = new_user()
    paper = new_paper(api, headers, database_url)
    ai_item(database_url, paper["id"])
    got = api.get(f"/papers/{paper['id']}", headers=headers).json()
    assert got["extraction"] == "none" and got["extraction_reason"] is None
    assert got["item_count"] == 1
    assert api.get(f"/papers/{paper['id']}", headers=new_user()).status_code == 404


def test_items_in_field_order_without_removed_ones(api, new_user, knows_resnet, database_url):
    headers = new_user()
    paper = new_paper(api, headers, database_url)
    ai_item(database_url, paper["id"], "datasets", "ImageNet")
    ai_item(database_url, paper["id"], "models", "ResNet-152")
    hidden = ai_item(database_url, paper["id"], "models", "VGG-19", position=1)
    api.delete(f"/items/{hidden}", headers=headers)
    items = api.get(f"/papers/{paper['id']}/items", headers=headers).json()
    assert [(i["field"], i["value"]) for i in items] == [
        ("models", "ResNet-152"),
        ("datasets", "ImageNet"),
    ]
    assert items[0]["evidence"] == "verified" and items[0]["edited"] is False


def test_a_users_own_item_is_checked_like_the_ais(api, new_user, knows_resnet, database_url):
    headers = new_user()
    paper = new_paper(api, headers, database_url)
    url = f"/papers/{paper['id']}/items"

    # The quote is on page 2, not page 1: verified, and the page is corrected.
    found = api.post(
        url,
        headers=headers,
        json={"field": "models", "value": "ResNet-152", "quote": PAGE_2, "page": 1},
    ).json()
    assert (found["evidence"], found["page"], found["origin"]) == ("verified", 2, "user")

    invented = api.post(
        url,
        headers=headers,
        json={"field": "models", "value": "X", "quote": "A sentence that is not there.", "page": 1},
    ).json()
    assert invented["evidence"] == "unverified" and invented["position"] == 1

    no_source = api.post(url, headers=headers, json={"field": "findings", "value": "It works."})
    assert no_source.json()["evidence"] == "unverified"

    half = api.post(url, headers=headers, json={"field": "models", "value": "Y", "quote": "q"})
    assert half.status_code == 422
    wrong_field = api.post(url, headers=headers, json={"field": "authors", "value": "Y"})
    assert wrong_field.status_code == 422
    too_far = {"field": "models", "value": "Y", "quote": PAGE_2, "page": 9}
    assert api.post(url, headers=headers, json=too_far).status_code == 422


def test_a_quote_needs_the_paper_read_first(api, new_user, knows_resnet):
    headers = new_user()
    paper = add(api, headers, create(api, headers)["id"]).json()
    body = {"field": "models", "value": "ResNet", "quote": PAGE_2, "page": 2}
    assert api.post(f"/papers/{paper['id']}/items", headers=headers, json=body).status_code == 409


def test_editing_an_ai_item_keeps_what_the_ai_said(api, new_user, knows_resnet, database_url):
    headers = new_user()
    paper = new_paper(api, headers, database_url)
    item = ai_item(database_url, paper["id"])

    edited = api.patch(f"/items/{item}", headers=headers, json={"value": "ImageNet-1k"}).json()
    assert (edited["value"], edited["origin"], edited["edited"]) == ("ImageNet-1k", "user", True)
    assert edited["evidence"] == "verified"  # the quote didn't change
    api.patch(f"/items/{item}", headers=headers, json={"value": "ImageNet 2012"})
    assert row(database_url, item)[1] == "ImageNet"  # the AI's first version stays

    removed_source = api.patch(
        f"/items/{item}", headers=headers, json={"quote": None, "page": None}
    ).json()
    assert removed_source["evidence"] == "unverified" and removed_source["quote"] is None

    bad = {"quote": "only a quote"}
    assert api.patch(f"/items/{item}", headers=headers, json=bad).status_code == 422
    assert api.patch(f"/items/{item}", headers=headers, json={}).status_code == 422


def test_removing_hides_ai_items_and_deletes_own_items(api, new_user, knows_resnet, database_url):
    headers = new_user()
    paper = new_paper(api, headers, database_url)
    ai = ai_item(database_url, paper["id"])
    own = api.post(
        f"/papers/{paper['id']}/items", headers=headers, json={"field": "models", "value": "Z"}
    ).json()["id"]

    assert api.delete(f"/items/{ai}", headers=headers).status_code == 204
    assert row(database_url, ai)[2] is True  # kept, hidden: re-processing won't bring it back
    assert api.delete(f"/items/{own}", headers=headers).status_code == 204
    assert row(database_url, own) is None
    assert api.delete(f"/items/{ai}", headers=headers).status_code == 404  # already removed


def test_other_peoples_items_are_out_of_reach(api, new_user, knows_resnet, database_url):
    paper = new_paper(api, new_user(), database_url)
    item = ai_item(database_url, paper["id"])
    stranger = new_user()
    assert api.get(f"/papers/{paper['id']}/items", headers=stranger).status_code == 404
    assert api.patch(f"/items/{item}", headers=stranger, json={"value": "x"}).status_code == 404
    assert api.delete(f"/items/{item}", headers=stranger).status_code == 404
    assert api.delete(f"/items/{uuid4()}", headers=stranger).status_code == 404
    assert row(database_url, item)[3] == "ImageNet"


def test_confirming_the_pdf_queues_a_mismatched_paper(api, new_user, knows_resnet, database_url):
    headers = new_user()
    paper = new_paper(api, headers, database_url)
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute("select pgmq.purge_queue('papers')")
        connection.execute("update papers set extraction = 'mismatch' where id = %s", [paper["id"]])
    confirmed = api.post(f"/papers/{paper['id']}/confirm-pdf", headers=headers).json()
    assert confirmed["status"] == "queued"
    assert jobs_for(database_url, paper["id"]) == 1
    assert api.post(f"/papers/{paper['id']}/confirm-pdf", headers=new_user()).status_code == 404


def test_usage_shows_papers_extracted_this_month(api, new_user, knows_resnet, database_url):
    headers = new_user()
    project = create(api, headers)
    usage = api.get("/me/usage", headers=headers).json()
    assert usage["papers_extracted"] == 0 and usage["papers_allowed"] == 20
    with psycopg.connect(database_url, autocommit=True) as connection:
        owner = connection.execute(
            "select owner_id from projects where id = %s", [project["id"]]
        ).fetchone()[0]
        connection.execute(
            """insert into llm_usage (user_id, month, papers)
               values (%s, date_trunc('month', now())::date, 3),
                      (%s, date_trunc('month', now() - interval '40 days')::date, 9)""",
            [owner, owner],
        )
    assert api.get("/me/usage", headers=headers).json()["papers_extracted"] == 3
