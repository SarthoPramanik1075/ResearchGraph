"""What the paper viewer needs: highlight boxes and free copies (Phase 3, Task 5)."""

import hashlib

import psycopg
from psycopg.types.json import Jsonb
from researchgraph_api.highlight import boxes

from .test_projects import create
from .test_search_and_papers import add

PAGE = "Deep networks are hard to train.\nWe propose residual learning to ease this."
# [page, x0, y0, x1, y1, start, end] as the worker saves them: two lines on page 1.
LINES = [[1, 100, 100, 420, 112, 0, 32], [1, 100, 114, 500, 126, 33, 75]]


def test_a_box_per_line_and_only_the_part_quoted():
    # "residual learning to ease this." is the end of line 2.
    start = PAGE.index("residual")
    found = boxes(LINES, 1, start, len(PAGE), 600, 800)
    assert found == [[round((100 + 400 * (start - 33) / 42) / 600, 4), 0.1425, 0.8333, 0.1575]]
    # Across both lines: two boxes. Another page: none.
    assert len(boxes(LINES, 1, 10, 50, 600, 800)) == 2
    assert boxes(LINES, 2, 10, 50, 600, 800) == []


def read_paper(database_url, paper_id, origin="upload", url=None, data=b"%PDF-1.4 test"):
    sha = hashlib.sha256(data).hexdigest()
    with psycopg.connect(database_url, autocommit=True) as db:
        db.execute(
            """insert into paper_files (paper_id, storage_path, source_url, origin, sha256,
                                        size_bytes)
               values (%s, %s, %s, %s, %s, %s)""",
            [paper_id, None if url else f"x/{sha}.pdf", url, origin, sha, len(data)],
        )
        db.execute(
            """insert into paper_texts (sha256, page_count, pages, lines, parser_version)
               values (%s, 1, %s, %s, 'test') on conflict (sha256) do nothing""",
            [sha, Jsonb([{"text": PAGE, "width": 600, "height": 800}]), Jsonb(LINES)],
        )


def test_items_come_with_their_highlight(api, new_user, knows_resnet, database_url):
    headers = new_user()
    paper = add(api, headers, create(api, headers)["id"]).json()
    read_paper(database_url, paper["id"], data=b"%PDF-1.4 highlight")
    # A quote the user typed is found by the API (it has no saved position).
    added = api.post(
        f"/papers/{paper['id']}/items",
        json={"field": "method", "value": "Residual learning",
              "quote": "We propose residual learning to ease this.", "page": 1},
        headers=headers,
    )  # fmt: skip
    assert added.status_code == 201
    unverified = api.post(
        f"/papers/{paper['id']}/items",
        json={"field": "models", "value": "VGG"},
        headers=headers,
    )
    assert unverified.status_code == 201
    items = {i["value"]: i for i in api.get(f"/papers/{paper['id']}/items", headers=headers).json()}
    assert items["Residual learning"]["boxes"] == [[0.1667, 0.1425, 0.8333, 0.1575]]
    assert items["VGG"]["boxes"] == []


def test_free_copy_is_passed_through_if_unchanged(api, new_user, knows_resnet, database_url, web):
    headers = new_user()
    paper = add(api, headers, create(api, headers)["id"]).json()
    url = "https://arxiv.org/pdf/1512.03385"
    pdf = b"%PDF-1.4 the free copy"
    read_paper(database_url, paper["id"], origin="open_access", url=url, data=pdf)
    path = f"/papers/{paper['id']}/free-copy"

    assert api.get(path, headers=headers).status_code == 502  # the site is down
    web.files[url] = pdf
    answer = api.get(path, headers=headers)
    assert answer.status_code == 200
    assert answer.content == pdf
    assert answer.headers["content-type"] == "application/pdf"
    # Someone else's paper doesn't exist for you.
    assert api.get(path, headers=new_user()).status_code == 404
    # A different file now: its pages may not match the highlights.
    web.files[url] = b"%PDF-1.4 a new version"
    assert api.get(path, headers=headers).status_code == 409


def test_an_uploaded_pdf_has_no_free_copy(api, new_user, knows_resnet, database_url):
    headers = new_user()
    paper = add(api, headers, create(api, headers)["id"]).json()
    read_paper(database_url, paper["id"], data=b"%PDF-1.4 uploaded")
    assert api.get(f"/papers/{paper['id']}/free-copy", headers=headers).status_code == 404
