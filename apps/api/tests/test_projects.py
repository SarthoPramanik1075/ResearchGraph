import pytest


def create(api, headers, name="Vision transformers", **fields):
    response = api.post("/projects", json={"name": name, **fields}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_create_list_rename_and_delete(api, new_user):
    me = new_user()
    project = create(api, me, "  Vision transformers  ", description="Review for my thesis")
    assert project["name"] == "Vision transformers"  # spaces are removed
    assert project["paper_count"] == 0

    assert [p["id"] for p in api.get("/projects", headers=me).json()] == [project["id"]]

    renamed = api.patch(f"/projects/{project['id']}", json={"name": "ViT"}, headers=me).json()
    assert (renamed["name"], renamed["description"]) == ("ViT", "Review for my thesis")
    assert renamed["updated_at"] > project["updated_at"]

    assert api.delete(f"/projects/{project['id']}", headers=me).status_code == 204
    assert api.get("/projects", headers=me).json() == []


def test_the_most_recently_changed_project_comes_first(api, new_user):
    me = new_user()
    first, second = create(api, me, "First"), create(api, me, "Second")
    api.patch(f"/projects/{first['id']}", json={"description": "changed"}, headers=me)
    names = [p["name"] for p in api.get("/projects", headers=me).json()]
    assert names == ["First", "Second"]
    assert second  # created, then overtaken by the change to First


def test_nobody_can_see_or_change_another_persons_project(api, new_user):
    owner, stranger = new_user(), new_user()
    project = create(api, owner)
    url = f"/projects/{project['id']}"

    assert api.get("/projects", headers=stranger).json() == []
    for response in [
        api.get(url, headers=stranger),
        api.patch(url, json={"name": "Mine now"}, headers=stranger),
        api.delete(url, headers=stranger),
    ]:
        assert response.status_code == 404
        assert response.json()["detail"] == "This project doesn't exist, or it isn't yours."

    assert api.get(url, headers=owner).json()["name"] == "Vision transformers"


def test_signed_out_requests_are_refused(api):
    for response in [
        api.get("/projects"),
        api.post("/projects", json={"name": "x"}),
        api.get("/projects/00000000-0000-0000-0000-000000000000"),
    ]:
        assert response.status_code == 401


@pytest.mark.parametrize(
    "body",
    [{"name": ""}, {"name": "   "}, {"name": "x" * 201}, {"name": "x", "owner_id": "me"}, {}],
)
def test_invalid_projects_are_refused(api, new_user, body):
    assert api.post("/projects", json=body, headers=new_user()).status_code == 422


def test_unknown_or_malformed_ids_give_a_clear_answer(api, new_user):
    me = new_user()
    assert api.get("/projects/00000000-0000-0000-0000-000000000000", headers=me).status_code == 404
    assert api.get("/projects/not-an-id", headers=me).status_code == 422


def test_paper_count(api, new_user, db):
    me = new_user()
    project = create(api, me)
    with db.transaction():
        for title in ("One", "Two"):
            db.execute(
                "insert into papers (project_id, title, source) values (%s, %s, 'id')",
                [project["id"], title],
            )
    db.commit()
    assert api.get(f"/projects/{project['id']}", headers=me).json()["paper_count"] == 2
