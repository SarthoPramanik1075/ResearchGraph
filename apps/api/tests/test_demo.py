"""The public, read-only demo project (Phase 6)."""

import psycopg
import pytest

from .test_compare import item, paper
from .test_projects import create


def make_demo(database_url, project_id):
    with psycopg.connect(database_url, autocommit=True) as db:
        db.execute("update projects set is_demo = false where is_demo")
        db.execute("update projects set is_demo = true where id = %s", [project_id])


@pytest.fixture
def demo(api, new_user, database_url):
    headers = new_user()
    project = create(api, headers, name="Demo review")
    vit = paper(database_url, project["id"], "An image is worth 16x16 words", 2021)
    item(database_url, vit, "models", "ViT")
    item(database_url, vit, "datasets", "ImageNet")
    make_demo(database_url, project["id"])
    # The owner opening the Graph tab builds the graph the demo shows.
    api.get(f"/projects/{project['id']}/graph", headers=headers)
    return {"project": project, "paper": vit, "headers": headers}


def test_anyone_can_read_the_demo(api, demo):
    body = api.get("/demo").json()  # no sign-in
    assert body["project"]["name"] == "Demo review"
    assert [p["title"] for p in body["papers"]] == ["An image is worth 16x16 words"]

    paper_id = demo["paper"]
    assert api.get(f"/demo/papers/{paper_id}").json()["title"].startswith("An image")
    values = {i["value"] for i in api.get(f"/demo/papers/{paper_id}/items").json()}
    assert values == {"ViT", "ImageNet"}

    table = api.get("/demo/compare").json()
    assert table["papers"][0]["id"] == paper_id
    assert api.get("/demo/compare.csv").status_code == 200
    assert "ImageNet" in api.get("/demo/compare.md").text

    graph = api.get("/demo/graph").json()
    imagenet = next(n for n in graph["nodes"] if n["label"] == "ImageNet")
    entity = api.get(f"/demo/entities/{imagenet['id']}").json()
    assert entity["papers"][0]["id"] == paper_id


def test_only_the_demo_is_public(api, demo, new_user, database_url):
    other = create(api, new_user(), name="Private review")
    private = paper(database_url, other["id"], "A private paper")
    for path in (f"/demo/papers/{private}", f"/demo/papers/{private}/items",
                 f"/demo/papers/{private}/file", f"/demo/papers/{private}/free-copy"):  # fmt: skip
        assert api.get(path).status_code == 404, path
    # A paper of another project can't be slipped into the demo's comparison either.
    assert api.get(f"/demo/compare?papers={private}").status_code == 404


def test_the_demo_is_read_only(api, demo):
    paper_id = demo["paper"]
    attempts = [
        ("POST", f"/demo/papers/{paper_id}/items", {"field": "models", "value": "X"}),
        ("PATCH", f"/demo/papers/{paper_id}", {"title": "Changed"}),
        ("DELETE", f"/demo/papers/{paper_id}", None),
        ("POST", "/demo/merges", {"a": paper_id, "b": paper_id}),
    ]
    for method, path, body in attempts:
        assert api.request(method, path, json=body).status_code in (404, 405), path
    # And the owner's routes still need the owner.
    project_id = demo["project"]["id"]
    assert api.get(f"/projects/{project_id}/papers").status_code == 401


def test_no_demo_and_only_one_demo(api, demo, new_user, database_url):
    with psycopg.connect(database_url, autocommit=True) as db:
        second = create(api, new_user(), name="Another")
        with pytest.raises(psycopg.errors.UniqueViolation):
            db.execute("update projects set is_demo = true where id = %s", [second["id"]])
        db.execute("update projects set is_demo = false where is_demo")
    assert api.get("/demo").status_code == 404
    assert api.get("/demo/graph").status_code == 404
