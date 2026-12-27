"""PDF upload, links and removal through the API."""

import hashlib

import psycopg

from .helpers import make_pdf
from .test_projects import create
from .test_search_and_papers import add

RESNET_PAGE = make_pdf(
    "arXiv:1512.03385v1 [cs.CV] 10 Dec 2015",
    "Deep Residual Learning for Image Recognition",
    "Kaiming He  Xiangyu Zhang  Shaoqing Ren  Jian Sun",
)
OWN_NOTES = make_pdf("Some notes of my own", title="Notes on residual networks")


def upload(api, headers, project_id, data, name="paper.pdf"):
    return api.post(
        f"/projects/{project_id}/papers/pdf",
        content=data,
        headers=headers | {"Content-Type": "application/pdf", "X-File-Name": name},
    )


def attach(api, headers, paper_id, data):
    return api.post(
        f"/papers/{paper_id}/file",
        content=data,
        headers=headers | {"Content-Type": "application/pdf"},
    )


def usage(api, headers):
    return api.get("/me/usage", headers=headers).json()["pdf_bytes_used"]


def test_a_pdf_confirmed_by_openalex_becomes_a_full_paper(api, new_user, knows_resnet, storage):
    headers = new_user()
    project = create(api, headers)
    response = upload(api, headers, project["id"], RESNET_PAGE)
    assert response.status_code == 200
    body = response.json()
    assert body["result"] == "added" and body["matched"] is True
    paper = body["paper"]
    assert paper["openalex_id"] == "W2949650786"
    assert paper["source"] == "pdf" and paper["has_pdf"] is True
    sha = hashlib.sha256(RESNET_PAGE).hexdigest()
    (path,) = storage.files
    assert path.endswith(f"/{sha}.pdf")
    assert storage.files[path] == RESNET_PAGE
    assert usage(api, headers) == len(RESNET_PAGE)


def test_an_id_whose_title_is_not_in_the_pdf_is_not_trusted(api, new_user, knows_resnet, storage):
    # The PDF mentions ResNet's arXiv ID, but it is another paper: OpenAlex's
    # title isn't on its first page, so we don't claim it is ResNet.
    other = make_pdf("A survey that cites arXiv:1512.03385", "Some Other Title")
    headers = new_user()
    project = create(api, headers)
    body = upload(api, headers, project["id"], other, "my_survey.pdf").json()
    assert body["matched"] is False
    assert body["paper"]["title"] == "my survey"
    assert body["paper"]["openalex_id"] is None


def test_a_pdf_without_ids_uses_its_own_title(api, new_user, openalex, storage):
    headers = new_user()
    project = create(api, headers)
    body = upload(api, headers, project["id"], OWN_NOTES).json()
    assert body["paper"]["title"] == "Notes on residual networks"
    assert openalex.calls == []


def test_the_same_pdf_twice_in_a_project_is_refused(api, new_user, openalex, storage):
    headers = new_user()
    project = create(api, headers)
    assert upload(api, headers, project["id"], OWN_NOTES).status_code == 200
    again = upload(api, headers, project["id"], OWN_NOTES)
    assert again.status_code == 409
    assert "already in the project" in again.json()["detail"]


def test_a_pdf_for_a_paper_already_here_is_attached_to_it(api, new_user, knows_resnet, storage):
    headers = new_user()
    project = create(api, headers)
    paper = add(api, headers, project["id"]).json()
    body = upload(api, headers, project["id"], RESNET_PAGE).json()
    assert body["result"] == "attached"
    assert body["paper"]["id"] == paper["id"]
    assert body["paper"]["has_pdf"] is True
    # A different PDF of the same paper, now that it has one: refused.
    second = make_pdf("Deep Residual Learning for Image Recognition", "arXiv:1512.03385")
    again = upload(api, headers, project["id"], second)
    assert again.status_code == 409
    assert "with a PDF" in again.json()["detail"]


def test_the_same_pdf_in_two_projects_is_stored_and_counted_once(api, new_user, openalex, storage):
    headers = new_user()
    one, two = create(api, headers, "One"), create(api, headers, "Two")
    upload(api, headers, one["id"], OWN_NOTES)
    upload(api, headers, two["id"], OWN_NOTES)
    assert len(storage.uploads) == 1
    assert usage(api, headers) == len(OWN_NOTES)
    # Deleting one project keeps the file the other one uses...
    api.delete(f"/projects/{one['id']}", headers=headers)
    assert len(storage.files) == 1
    # ...and deleting the second removes it.
    api.delete(f"/projects/{two['id']}", headers=headers)
    assert storage.files == {}
    assert usage(api, headers) == 0


def test_the_50_mb_allowance(api, new_user, openalex, storage, database_url):
    headers = new_user()
    project = create(api, headers)
    first = upload(api, headers, project["id"], OWN_NOTES).json()["paper"]
    # Pretend that file is nearly 50 MB, so the next one can't fit.
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute(
            "update paper_files set size_bytes = %s where paper_id = %s",
            [50 * 1024 * 1024 - 100, first["id"]],
        )
    response = upload(api, headers, project["id"], make_pdf("Another paper", title="Another one"))
    assert response.status_code == 409
    assert "doesn't fit in your 50 MB" in response.json()["detail"]
    assert len(storage.uploads) == 1
    # Replacing the big file with a small one is fine: it frees its space.
    assert (
        attach(api, headers, first["id"], make_pdf("Smaller", title="Smaller file")).status_code
        == 200
    )


def test_files_that_are_not_pdfs_or_too_big(api, new_user, openalex, storage):
    headers = new_user()
    project = create(api, headers)
    not_pdf = upload(api, headers, project["id"], b"just text")
    assert not_pdf.status_code == 422
    assert not_pdf.json()["detail"] == "This file isn't a PDF."
    empty = upload(api, headers, project["id"], b"")
    assert empty.status_code == 422
    big = upload(api, headers, project["id"], b"%PDF-" + b"0" * (20 * 1024 * 1024))
    assert big.status_code == 413
    assert big.json()["detail"] == "This PDF is over 20 MB."
    locked = upload(api, headers, project["id"], make_pdf("x", password="pw"))
    assert locked.status_code == 422
    assert storage.files == {}
    assert api.get(f"/projects/{project['id']}/papers", headers=headers).json() == []


def test_attach_replace_link_and_remove(api, new_user, knows_resnet, storage):
    headers = new_user()
    project = create(api, headers)
    paper = add(api, headers, project["id"]).json()
    assert paper["has_pdf"] is False
    assert api.get(f"/papers/{paper['id']}/file", headers=headers).status_code == 404

    assert attach(api, headers, paper["id"], RESNET_PAGE).json()["has_pdf"] is True
    link = api.get(f"/papers/{paper['id']}/file", headers=headers).json()
    assert link["expires_in"] == 300
    assert link["url"].startswith("https://example.supabase.co/storage/v1/object/sign/papers/")

    # Replacing deletes the old file, which nothing else uses.
    attach(api, headers, paper["id"], OWN_NOTES)
    assert list(storage.files.values()) == [OWN_NOTES]

    assert api.delete(f"/papers/{paper['id']}/file", headers=headers).status_code == 204
    assert storage.files == {}
    papers = api.get(f"/projects/{project['id']}/papers", headers=headers).json()
    assert papers[0]["has_pdf"] is False


def test_removing_a_paper_removes_its_pdf(api, new_user, openalex, storage):
    headers = new_user()
    project = create(api, headers)
    paper = upload(api, headers, project["id"], OWN_NOTES).json()["paper"]
    assert api.delete(f"/papers/{paper['id']}", headers=headers).status_code == 204
    assert storage.files == {}


def test_nobody_can_reach_another_persons_pdfs(api, new_user, openalex, storage):
    owner, stranger = new_user(), new_user()
    project = create(api, owner)
    paper = upload(api, owner, project["id"], OWN_NOTES).json()["paper"]
    url = f"/papers/{paper['id']}/file"
    assert api.get(url, headers=stranger).status_code == 404
    assert api.delete(url, headers=stranger).status_code == 404
    assert attach(api, stranger, paper["id"], RESNET_PAGE).status_code == 404
    assert upload(api, stranger, project["id"], RESNET_PAGE).status_code == 404
    assert api.get(url).status_code == 401
    assert upload(api, {}, project["id"], OWN_NOTES).status_code == 401
    assert api.get("/me/usage").status_code == 401
    assert len(storage.files) == 1


def test_storage_being_down_gives_a_plain_message(api, new_user, openalex, storage):
    storage.down = True
    headers = new_user()
    project = create(api, headers)
    response = upload(api, headers, project["id"], OWN_NOTES)
    assert response.status_code == 502
    assert response.json()["detail"].startswith("File storage isn't answering.")
    # Nothing half-saved: the paper was not added either.
    assert api.get(f"/projects/{project['id']}/papers", headers=headers).json() == []


def test_only_our_website_may_call_from_a_browser(api):
    def preflight(origin):
        return api.options(
            "/me/usage",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,x-file-name",
            },
        )

    assert preflight("http://localhost:3000").headers.get("access-control-allow-origin") == (
        "http://localhost:3000"
    )
    assert "access-control-allow-origin" not in preflight("https://evil.example").headers


def test_a_new_pdf_needs_confirming_again(api, new_user, knows_resnet, storage, database_url):
    headers = new_user()
    project = create(api, headers)
    paper = add(api, headers, project["id"]).json()
    attach(api, headers, paper["id"], RESNET_PAGE)
    api.post(f"/papers/{paper['id']}/confirm-pdf", headers=headers)

    def confirmed() -> bool:
        with psycopg.connect(database_url) as db:
            return db.execute(
                "select pdf_confirmed from papers where id = %s", [paper["id"]]
            ).fetchone()[0]

    attach(api, headers, paper["id"], RESNET_PAGE)  # the same file again
    assert confirmed()
    attach(api, headers, paper["id"], OWN_NOTES)
    assert not confirmed()
