"""GET /search, and adding papers to a project."""

import httpx
import pytest

from .helpers import sample_search, sample_work
from .test_projects import create

RESNET = "W2949650786"


def test_search_needs_sign_in(api, openalex):
    assert api.get("/search", params={"q": "resnet"}).status_code == 401
    assert openalex.calls == []


def test_search_returns_cleaned_results(api, new_user, openalex):
    response = api.get("/search", params={"q": "deep residual learning"}, headers=new_user())
    assert response.status_code == 200
    body = response.json()
    assert body["count"] == sample_search()["meta"]["count"]
    assert body["page"] == 1 and body["page_size"] == 25
    assert body["last_page"] == 334  # 8,330 results / 25 per page, rounded up
    assert body["results"][0]["openalex_id"] == RESNET
    assert body["results"][0]["arxiv_id"] == "1512.03385"


def test_pages_stop_at_10000_results(api, new_user, openalex):
    huge = sample_search()
    huge["meta"]["count"] = 2_000_000
    openalex.reply = lambda request: httpx.Response(200, json=huge)
    body = api.get("/search", params={"q": "learning"}, headers=new_user()).json()
    assert body["count"] == 2_000_000
    assert body["last_page"] == 400


def test_four_pages_come_from_one_openalex_request(api, new_user, openalex):
    many = sample_search()
    first = many["results"][0]
    many["results"] = [first | {"id": f"https://openalex.org/W{n}"} for n in range(1, 101)]
    openalex.reply = lambda request: httpx.Response(200, json=many)
    headers = new_user()
    pages = [
        api.get("/search", params={"q": "x", "page": p}, headers=headers).json() for p in (1, 2, 4)
    ]
    assert [p["results"][0]["openalex_id"] for p in pages] == ["W1", "W26", "W76"]
    assert len(openalex.calls) == 1
    api.get("/search", params={"q": "x", "page": 5}, headers=headers)
    assert openalex.calls[-1].url.params["page"] == "2"


def test_filters_are_passed_on(api, new_user, openalex):
    params = {"q": "vit", "year_from": 2020, "year_to": 2022, "type": "preprint"}
    assert api.get("/search", params=params, headers=new_user()).status_code == 200
    assert openalex.calls[0].url.params["filter"] == "publication_year:2020-2022,type:preprint"


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"q": "   "},
        {"q": "x", "type": "poem"},
        {"q": "x", "year_from": 2022, "year_to": 2020},
        {"q": "x", "page": 401},
        {"q": "x" * 301},
    ],
)
def test_bad_searches_are_refused(api, new_user, openalex, params):
    assert api.get("/search", params=params, headers=new_user()).status_code == 422
    assert openalex.calls == []


def test_openalex_problems_reach_the_user_as_plain_messages(api, new_user, openalex):
    openalex.reply = lambda request: httpx.Response(429, json={"reason": "daily_budget"})
    response = api.get("/search", params={"q": "x"}, headers=new_user())
    assert response.status_code == 503
    assert "tomorrow" in response.json()["detail"]


def add(api, headers, project_id, openalex_id=RESNET):
    body = {"openalex_id": openalex_id}
    return api.post(f"/projects/{project_id}/papers", json=body, headers=headers)


def test_add_a_paper_and_list_it(api, new_user, openalex):
    openalex.reply = lambda request: httpx.Response(200, json=sample_work())
    headers = new_user()
    project = create(api, headers)
    response = add(api, headers, project["id"])
    assert response.status_code == 201
    paper = response.json()
    assert paper["title"] == "Deep Residual Learning for Image Recognition"
    assert paper["source"] == "search"
    papers = api.get(f"/projects/{project['id']}/papers", headers=headers).json()
    assert [p["id"] for p in papers] == [paper["id"]]
    assert api.get(f"/projects/{project['id']}", headers=headers).json()["paper_count"] == 1


def test_adding_the_same_paper_twice_is_refused_politely(api, new_user, openalex):
    openalex.reply = lambda request: httpx.Response(200, json=sample_work())
    headers = new_user()
    project = create(api, headers)
    assert add(api, headers, project["id"]).status_code == 201
    again = add(api, headers, project["id"])
    assert again.status_code == 409
    assert again.json()["detail"] == "This paper is already in this project."


def test_the_same_paper_under_another_openalex_id_is_also_refused(api, new_user, openalex):
    # OpenAlex sometimes has two records for one paper; the DOI catches it.
    twin = sample_work() | {"id": "https://openalex.org/W999"}
    openalex.reply = lambda request: httpx.Response(
        200, json=twin if request.url.path.endswith("W999") else sample_work()
    )
    headers = new_user()
    project = create(api, headers)
    assert add(api, headers, project["id"]).status_code == 201
    assert add(api, headers, project["id"], "W999").status_code == 409


def test_the_same_paper_can_be_in_two_projects(api, new_user, openalex):
    openalex.reply = lambda request: httpx.Response(200, json=sample_work())
    headers = new_user()
    for name in ("One", "Two"):
        assert add(api, headers, create(api, headers, name)["id"]).status_code == 201


def test_nobody_can_add_to_or_read_another_persons_project(api, new_user, openalex):
    openalex.reply = lambda request: httpx.Response(200, json=sample_work())
    owner, stranger = new_user(), new_user()
    project = create(api, owner)
    assert add(api, stranger, project["id"]).status_code == 404
    assert api.get(f"/projects/{project['id']}/papers", headers=stranger).status_code == 404
    # The check happens before OpenAlex is asked anything.
    assert openalex.calls == []


@pytest.mark.parametrize(
    "body", [{}, {"openalex_id": "not-an-id"}, {"openalex_id": RESNET, "x": 1}]
)
def test_bad_papers_are_refused(api, new_user, openalex, body):
    headers = new_user()
    project = create(api, headers)
    response = api.post(f"/projects/{project['id']}/papers", json=body, headers=headers)
    assert response.status_code == 422


def test_paper_routes_need_sign_in(api, new_user, openalex):
    project = create(api, new_user())
    assert api.get(f"/projects/{project['id']}/papers").status_code == 401
    assert add(api, {}, project["id"]).status_code == 401


def add_by(api, headers, project_id, identifier):
    body = {"identifier": identifier}
    return api.post(f"/projects/{project_id}/papers", json=body, headers=headers)


def test_add_by_arxiv_id_and_doi(api, new_user, openalex):
    openalex.reply = lambda request: httpx.Response(200, json=sample_work())
    headers = new_user()
    project = create(api, headers)
    response = add_by(api, headers, project["id"], "https://arxiv.org/abs/1512.03385v2")
    assert response.status_code == 201
    assert response.json()["source"] == "id"
    assert response.json()["arxiv_id"] == "1512.03385"
    assert openalex.calls[-1].url.path == "/works/arxiv:1512.03385"
    # The same paper by its DOI is already there.
    again = add_by(api, headers, project["id"], "doi:10.48550/arXiv.1512.03385")
    assert again.status_code == 409


def test_unknown_and_unreadable_ids(api, new_user, openalex):
    openalex.reply = lambda request: httpx.Response(404)
    headers = new_user()
    project = create(api, headers)
    unknown = add_by(api, headers, project["id"], "10.9999/nothing")
    assert unknown.status_code == 404
    assert unknown.json()["detail"] == "OpenAlex has no paper with the DOI 10.9999/nothing."
    unreadable = add_by(api, headers, project["id"], "resnet paper")
    assert unreadable.status_code == 422
    assert unreadable.json()["detail"] == "That doesn't look like a DOI or an arXiv ID."
    both = {"identifier": "1512.03385", "openalex_id": RESNET}
    assert (
        api.post(f"/projects/{project['id']}/papers", json=both, headers=headers).status_code == 422
    )


def a_paper(api, headers, openalex):
    openalex.reply = lambda request: httpx.Response(200, json=sample_work())
    project = create(api, headers)
    return project, add(api, headers, project["id"]).json()


def test_tags(api, new_user, openalex):
    headers = new_user()
    _, paper = a_paper(api, headers, openalex)
    tags = {"tags": [" vision ", "CNN", "cnn", "baseline"]}
    response = api.patch(f"/papers/{paper['id']}", json=tags, headers=headers)
    assert response.status_code == 200
    assert response.json()["tags"] == ["vision", "CNN", "baseline"]
    cleared = api.patch(f"/papers/{paper['id']}", json={"tags": []}, headers=headers)
    assert cleared.json()["tags"] == []


@pytest.mark.parametrize("tags", [[""], ["x" * 41], [f"t{n}" for n in range(21)], "vision", None])
def test_bad_tags_are_refused(api, new_user, openalex, tags):
    headers = new_user()
    _, paper = a_paper(api, headers, openalex)
    response = api.patch(f"/papers/{paper['id']}", json={"tags": tags}, headers=headers)
    assert response.status_code == 422


def test_remove_a_paper(api, new_user, openalex):
    headers = new_user()
    project, paper = a_paper(api, headers, openalex)
    assert api.delete(f"/papers/{paper['id']}", headers=headers).status_code == 204
    assert api.get(f"/projects/{project['id']}/papers", headers=headers).json() == []
    assert api.delete(f"/papers/{paper['id']}", headers=headers).status_code == 404
    # Removed papers can be added again.
    assert add(api, headers, project["id"]).status_code == 201


def test_nobody_can_change_or_remove_another_persons_paper(api, new_user, openalex):
    owner, stranger = new_user(), new_user()
    project, paper = a_paper(api, owner, openalex)
    url = f"/papers/{paper['id']}"
    assert api.patch(url, json={"tags": ["mine"]}, headers=stranger).status_code == 404
    assert api.delete(url, headers=stranger).status_code == 404
    assert api.patch(url, json={"tags": ["x"]}).status_code == 401
    assert api.delete(url).status_code == 401
    papers = api.get(f"/projects/{project['id']}/papers", headers=owner).json()
    assert papers[0]["tags"] == []


def test_unknown_or_malformed_paper_ids(api, new_user):
    headers = new_user()
    assert (
        api.delete("/papers/00000000-0000-0000-0000-000000000000", headers=headers).status_code
        == 404
    )
    assert api.delete("/papers/nope", headers=headers).status_code == 422
