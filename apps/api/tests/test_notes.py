"""Notes: create, list, change, delete, and who may do it."""

import pytest

from .test_projects import create


def new_note(api, headers, project_id, **fields):
    return api.post(f"/projects/{project_id}/notes", json=fields, headers=headers)


def test_create_list_change_and_delete(api, new_user):
    headers = new_user()
    project = create(api, headers)
    response = new_note(
        api,
        headers,
        project["id"],
        title="  To read ",
        body="Line one\n  Line two\n",
        tags=["todo", "TODO", " method "],
    )
    assert response.status_code == 201
    note = response.json()
    assert note["title"] == "To read"
    assert note["body"] == "Line one\n  Line two\n"  # kept exactly as typed
    assert note["tags"] == ["todo", "method"]

    changed = api.patch(f"/notes/{note['id']}", json={"body": "Done"}, headers=headers).json()
    assert changed["body"] == "Done"
    assert changed["title"] == "To read"  # untouched fields stay
    assert changed["updated_at"] > note["updated_at"]

    listed = api.get(f"/projects/{project['id']}/notes", headers=headers).json()
    assert [n["id"] for n in listed] == [note["id"]]

    assert api.delete(f"/notes/{note['id']}", headers=headers).status_code == 204
    assert api.get(f"/projects/{project['id']}/notes", headers=headers).json() == []
    assert api.delete(f"/notes/{note['id']}", headers=headers).status_code == 404


def test_an_empty_note_is_allowed(api, new_user):
    headers = new_user()
    project = create(api, headers)
    note = new_note(api, headers, project["id"]).json()
    assert (note["title"], note["body"], note["tags"]) == ("", "", [])


def test_the_most_recently_changed_note_comes_first(api, new_user):
    headers = new_user()
    project = create(api, headers)
    first = new_note(api, headers, project["id"], title="First").json()
    new_note(api, headers, project["id"], title="Second")
    api.patch(f"/notes/{first['id']}", json={"title": "First, edited"}, headers=headers)
    listed = api.get(f"/projects/{project['id']}/notes", headers=headers).json()
    assert [n["title"] for n in listed] == ["First, edited", "Second"]


def test_notes_change_the_projects_date(api, new_user):
    headers = new_user()
    project = create(api, headers)
    new_note(api, headers, project["id"], title="x")
    after = api.get(f"/projects/{project['id']}", headers=headers).json()
    assert after["updated_at"] > project["updated_at"]


@pytest.mark.parametrize(
    "body",
    [
        {"title": "x" * 201},
        {"body": "x" * 100_001},
        {"tags": ["x" * 41]},
        {"tags": [""]},
        {"tags": [f"t{n}" for n in range(21)]},
        {"colour": "red"},
    ],
)
def test_bad_notes_are_refused(api, new_user, body):
    headers = new_user()
    project = create(api, headers)
    assert new_note(api, headers, project["id"], **body).status_code == 422
    note = new_note(api, headers, project["id"]).json()
    assert api.patch(f"/notes/{note['id']}", json=body, headers=headers).status_code == 422


def test_nobody_can_reach_another_persons_notes(api, new_user):
    owner, stranger = new_user(), new_user()
    project = create(api, owner)
    note = new_note(api, owner, project["id"], title="Private").json()
    url = f"/notes/{note['id']}"
    assert api.get(f"/projects/{project['id']}/notes", headers=stranger).status_code == 404
    assert new_note(api, stranger, project["id"]).status_code == 404
    assert api.patch(url, json={"title": "Mine"}, headers=stranger).status_code == 404
    assert api.delete(url, headers=stranger).status_code == 404
    assert api.get(f"/projects/{project['id']}/notes").status_code == 401
    assert api.patch(url, json={"title": "x"}).status_code == 401
    listed = api.get(f"/projects/{project['id']}/notes", headers=owner).json()
    assert listed[0]["title"] == "Private"


def test_deleting_the_project_deletes_its_notes(api, new_user, database_url):
    import psycopg

    headers = new_user()
    project = create(api, headers)
    note = new_note(api, headers, project["id"]).json()
    api.delete(f"/projects/{project['id']}", headers=headers)
    with psycopg.connect(database_url) as connection:
        left = connection.execute("select count(*) from notes where id = %s", [note["id"]])
        assert left.fetchone()[0] == 0
