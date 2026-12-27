"""The project graph and merging names (Phase 5)."""

import psycopg

from .test_compare import item, paper
from .test_projects import create


def setup(api, headers, database_url):
    project = create(api, headers, name="Graph review")
    clip = paper(database_url, project["id"], "Learning transferable visual models", 2021)
    item(database_url, clip, "models", "CLIP")
    item(database_url, clip, "datasets", "ImageNet")
    item(database_url, clip, "method", "Contrastive training")  # not a node
    dg = paper(database_url, project["id"], "A survey of domain generalisation", 2025)
    item(database_url, dg, "models", "Contrastive Language-Image Pre-training (CLIP)")
    item(database_url, dg, "datasets", "imagenet", evidence="unverified")
    item(database_url, dg, "datasets", "PACS")
    return project, clip, dg


def nodes_by_label(graph):
    return {n["label"]: n for n in graph["nodes"]}


def test_names_become_shared_nodes(api, new_user, database_url):
    headers = new_user()
    project, clip, dg = setup(api, headers, database_url)
    graph = api.get(f"/projects/{project['id']}/graph", headers=headers).json()
    nodes = nodes_by_label(graph)
    # "ImageNet" and "imagenet" are one node, used by both papers; methods aren't nodes.
    assert nodes["ImageNet"]["kind"] == "dataset" and nodes["ImageNet"]["degree"] == 2
    assert "imagenet" not in nodes and "Contrastive training" not in nodes
    assert nodes["Learning transferable visual models"]["kind"] == "paper"
    # Two spellings of CLIP stay apart until the user merges them.
    assert {"CLIP", "Contrastive Language-Image Pre-training (CLIP)"} <= set(nodes)
    assert graph["pending_merges"] == 1
    # An edge shows its best evidence: one verified item is enough.
    imagenet = nodes["ImageNet"]["id"]
    evidence = {e["paper_id"]: e["evidence"] for e in graph["edges"] if e["entity_id"] == imagenet}
    assert evidence == {clip: "verified", dg: "unverified"}

    detail = api.get(f"/projects/{project['id']}/entities/{imagenet}", headers=headers).json()
    assert detail["aliases"] == ["ImageNet"]
    assert [p["title"] for p in detail["papers"]] == [
        "Learning transferable visual models", "A survey of domain generalisation"
    ]  # fmt: skip
    assert detail["papers"][1]["items"][0]["value"] == "imagenet"


def test_merge_survives_a_rebuild_and_new_spellings_join(api, new_user, database_url):
    headers = new_user()
    project, clip, dg = setup(api, headers, database_url)
    base = f"/projects/{project['id']}"
    [suggestion] = api.get(f"{base}/merge-suggestions", headers=headers).json()
    assert suggestion["reason"] == "abbreviation"
    pair = {"a": suggestion["a"]["id"], "b": suggestion["b"]["id"]}
    assert api.post(f"{base}/merges", json=pair, headers=headers).status_code == 204

    item(database_url, dg, "models", "clip")  # read again later, another spelling
    nodes = nodes_by_label(api.get(f"{base}/graph", headers=headers).json())
    merged = [n for n in nodes.values() if n["kind"] == "model"]
    assert len(merged) == 1 and merged[0]["degree"] == 2
    detail = api.get(f"{base}/entities/{merged[0]['id']}", headers=headers).json()
    assert len(detail["aliases"]) == 2
    assert api.get(f"{base}/merge-suggestions", headers=headers).json() == []

    # The name shown can be any spelling, but only a spelling.
    other = next(a for a in detail["aliases"] if a != detail["name"])
    path = f"{base}/entities/{merged[0]['id']}"
    assert api.patch(path, json={"name": other}, headers=headers).json()["name"] == other
    assert api.patch(path, json={"name": "Made up"}, headers=headers).status_code == 422


def test_not_the_same_is_remembered(api, new_user, database_url):
    headers = new_user()
    project, *_ = setup(api, headers, database_url)
    base = f"/projects/{project['id']}"
    [suggestion] = api.get(f"{base}/merge-suggestions", headers=headers).json()
    pair = {"a": suggestion["a"]["id"], "b": suggestion["b"]["id"]}
    assert api.post(f"{base}/merge-rejections", json=pair, headers=headers).status_code == 204
    assert api.get(f"{base}/merge-suggestions", headers=headers).json() == []
    assert api.get(f"{base}/graph", headers=headers).json()["pending_merges"] == 0


def test_removed_items_leave_the_graph(api, new_user, database_url):
    headers = new_user()
    project, clip, dg = setup(api, headers, database_url)
    with psycopg.connect(database_url, autocommit=True) as db:
        db.execute("update extracted_items set hidden = true where value = 'PACS'")
    nodes = nodes_by_label(api.get(f"/projects/{project['id']}/graph", headers=headers).json())
    assert "PACS" not in nodes


def test_only_my_project_and_same_kind(api, new_user, database_url):
    headers = new_user()
    project, *_ = setup(api, headers, database_url)
    base = f"/projects/{project['id']}"
    assert api.get(f"{base}/graph", headers=new_user()).status_code == 404
    nodes = nodes_by_label(api.get(f"{base}/graph", headers=headers).json())
    pair = {"a": nodes["CLIP"]["id"], "b": nodes["ImageNet"]["id"]}
    assert api.post(f"{base}/merges", json=pair, headers=headers).status_code == 422
    stranger = new_user()
    other = create(api, stranger, name="Theirs")
    assert (
        api.post(f"/projects/{other['id']}/merges", json=pair, headers=stranger).status_code == 404
    )
