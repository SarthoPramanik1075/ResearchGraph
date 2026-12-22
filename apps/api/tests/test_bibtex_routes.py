"""POST /projects/{id}/papers/bibtex and GET /projects/{id}/bibtex."""

import httpx

from .helpers import sample_work
from .test_bibtex import DBLP, ZOTERO
from .test_projects import create
from .test_search_and_papers import add


def knows_only_resnet(request: httpx.Request) -> httpx.Response:
    """A fake OpenAlex that knows only the arXiv record of ResNet."""
    work = sample_work()
    if request.url.path != "/works":
        return httpx.Response(200, json=work)
    wanted = request.url.params["filter"].split(":", 1)[1].split("|")
    known = {"W2949650786", "10.48550/arxiv.1512.03385", "1512.03385"}
    results = [work] if known & set(wanted) else []
    return httpx.Response(200, json={"meta": {"count": len(results)}, "results": results})


def import_(api, headers, project_id, text):
    return api.post(f"/projects/{project_id}/papers/bibtex", json={"bibtex": text}, headers=headers)


def papers_of(api, headers, project_id):
    return api.get(f"/projects/{project_id}/papers", headers=headers).json()


def test_import_fills_gaps_from_openalex_but_keeps_the_files_own_fields(api, new_user, openalex):
    openalex.reply = knows_only_resnet
    headers = new_user()
    project = create(api, headers)
    response = import_(api, headers, project["id"], DBLP + ZOTERO)
    assert response.status_code == 200
    assert response.json() == {"added": 2, "already_here": 0, "problems": [], "note": None}
    papers = {p["venue"]: p for p in papers_of(api, headers, project["id"])}
    dblp = papers["CoRR"]
    assert dblp["source"] == "bibtex"
    assert dblp["authors"] == ["Kaiming He", "Xiangyu Zhang"]  # the file's, not OpenAlex's
    assert dblp["openalex_id"] == "W2949650786"  # filled in from OpenAlex
    assert dblp["abstract"].startswith("Deeper neural networks")  # filled in
    zotero = papers["2016 IEEE Conference on Computer Vision and Pattern Recognition (CVPR)"]
    assert zotero["openalex_id"] is None  # OpenAlex (here) doesn't know this DOI
    assert zotero["tags"] == ["vision", "baseline"]
    # One batch request per kind of ID, not one per paper.
    assert all(c.url.path == "/works" for c in openalex.calls)
    assert len(openalex.calls) <= 3


def test_importing_again_adds_nothing(api, new_user, openalex):
    openalex.reply = knows_only_resnet
    headers = new_user()
    project = create(api, headers)
    no_ids = "@misc{n, title={A Paper Without Any ID}}"
    import_(api, headers, project["id"], DBLP + no_ids)
    again = import_(api, headers, project["id"], DBLP + no_ids.replace("Paper", "paper"))
    assert again.json()["added"] == 0
    assert again.json()["already_here"] == 2


def test_a_paper_added_by_search_is_recognised(api, new_user, openalex):
    openalex.reply = knows_only_resnet
    headers = new_user()
    project = create(api, headers)
    assert add(api, headers, project["id"]).status_code == 201
    response = import_(api, headers, project["id"], DBLP)
    assert response.json()["already_here"] == 1


def test_problems_are_listed_and_the_rest_imported(api, new_user, openalex):
    openalex.reply = knows_only_resnet
    headers = new_user()
    project = create(api, headers)
    text = (
        "@misc{ok, title={Fine}}\n"
        "@misc{notitle, author={Someone}}\n"
        "@misc{unknown, doi={10.9999/x}}\n"
        "@misc{bad, title={Unclosed\n"
    )
    body = import_(api, headers, project["id"], text).json()
    assert body["added"] == 1
    assert body["problems"] == [
        {
            "entry": "line 4",
            "reason": "This entry couldn't be read. A brace or quote may be missing.",
        },
        {"entry": "notitle", "reason": "It has no title."},
        {
            "entry": "unknown",
            "reason": "It has no title, and OpenAlex doesn't know its DOI or arXiv ID.",
        },
    ]


def test_openalex_being_down_still_imports_the_file(api, new_user, openalex):
    openalex.reply = lambda request: httpx.Response(503)
    headers = new_user()
    project = create(api, headers)
    body = import_(api, headers, project["id"], ZOTERO).json()
    assert body["added"] == 1
    assert body["note"].startswith("OpenAlex isn't answering.")


def test_files_that_are_empty_too_big_or_too_long(api, new_user, openalex):
    headers = new_user()
    project = create(api, headers)
    assert import_(api, headers, project["id"], "no entries here").status_code == 422
    assert import_(api, headers, project["id"], "x" * 1_000_001).status_code == 422
    many = "".join(f"@misc{{k{n}, title={{T{n}}}}}\n" for n in range(501))
    response = import_(api, headers, project["id"], many)
    assert response.status_code == 422
    assert "at most 500" in response.json()["detail"]
    assert papers_of(api, headers, project["id"]) == []


def test_export_then_import_into_an_empty_project(api, new_user, openalex):
    openalex.reply = knows_only_resnet
    headers = new_user()
    first = create(api, headers, "Vision: CNNs & more!")
    import_(api, headers, first["id"], DBLP + ZOTERO + "@misc{n, title={No {IDs} at all}}")
    exported = api.get(f"/projects/{first['id']}/bibtex", headers=headers)
    assert exported.status_code == 200
    assert exported.headers["content-type"].startswith("application/x-bibtex")
    assert 'filename="vision-cnns-more.bib"' in exported.headers["content-disposition"]

    second = create(api, headers, "Copy")
    assert import_(api, headers, second["id"], exported.text).json()["added"] == 3
    fields = ["openalex_id", "doi", "arxiv_id", "title", "authors", "year", "venue", "abstract"]
    fields += ["tags", "type"]

    def same(project_id):
        return sorted(
            ({f: p[f] for f in fields} for p in papers_of(api, headers, project_id)),
            # Two papers share a title here, so the DOI decides their order.
            key=lambda p: (p["title"], p["doi"] or ""),
        )

    assert same(second["id"]) == same(first["id"])


def test_nobody_can_import_into_or_export_another_persons_project(api, new_user, openalex):
    owner, stranger = new_user(), new_user()
    project = create(api, owner)
    assert import_(api, stranger, project["id"], ZOTERO).status_code == 404
    assert api.get(f"/projects/{project['id']}/bibtex", headers=stranger).status_code == 404
    assert api.get(f"/projects/{project['id']}/bibtex").status_code == 401
    assert import_(api, {}, project["id"], ZOTERO).status_code == 401
    assert openalex.calls == []
