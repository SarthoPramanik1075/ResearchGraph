"""Papers side by side, and the CSV and Markdown exports (Phase 4)."""

import csv
import io
from uuid import uuid4

import psycopg

from .test_projects import create


def paper(database_url, project_id, title, year=2020, extraction="done", reason=None):
    with psycopg.connect(database_url, autocommit=True) as db:
        return str(
            db.execute(
                """insert into papers (project_id, title, year, source, status, extraction,
                                       extraction_reason)
                   values (%s, %s, %s, 'pdf', 'ready', %s, %s) returning id""",
                [project_id, title, year, extraction, reason],
            ).fetchone()[0]
        )


def item(database_url, paper_id, field, value, page=3, evidence="verified", **extra):
    columns = {"origin": "ai", "hidden": False, "ai_value": None} | extra
    with psycopg.connect(database_url, autocommit=True) as db:
        db.execute(
            """insert into extracted_items (paper_id, field, value, quote, page, evidence,
                                            origin, hidden, ai_value)
               values (%s, %s, %s, 'a quote', %s, %s, %s, %s, %s)""",
            [paper_id, field, value, page, evidence, columns["origin"], columns["hidden"],
             columns["ai_value"]],
        )  # fmt: skip


def project_with_papers(api, headers, database_url):
    project = create(api, headers, name="CLIP review")
    resnet = paper(database_url, project["id"], "Deep residual learning", 2015)
    item(database_url, resnet, "models", "ResNet-152", page=6, evidence="found_in_table")
    item(database_url, resnet, "models", "VGG-19", evidence="unverified")
    item(database_url, resnet, "datasets", "ImageNet")
    item(database_url, resnet, "method", "Removed by the user", hidden=True)
    item(database_url, resnet, "research_problem", "Not a column")
    vit = paper(database_url, project["id"], "An image is worth 16x16 words", 2021)
    item(database_url, vit, "method", '=HYPERLINK("x") | a pipe')
    private = paper(
        database_url, project["id"], "AdMat", None, extraction="private", reason="Not public."
    )
    return project, resnet, vit, private


def test_the_chosen_papers_in_order_with_their_evidence(api, new_user, database_url):
    headers = new_user()
    project, resnet, vit, private = project_with_papers(api, headers, database_url)
    path = f"/projects/{project['id']}/compare"

    table = api.get(path, params={"papers": f"{vit},{resnet},{private}"}, headers=headers).json()
    assert table["fields"] == ["method", "models", "datasets", "metrics", "findings",
                               "limitations"]  # fmt: skip
    assert [p["title"] for p in table["papers"]] == [
        "An image is worth 16x16 words", "Deep residual learning", "AdMat"
    ]  # fmt: skip
    resnet_items = table["papers"][1]["items"]
    # Removed items and fields that aren't columns are left out.
    assert [(i["field"], i["value"], i["evidence"]) for i in resnet_items] == [
        ("models", "ResNet-152", "found_in_table"),
        ("models", "VGG-19", "unverified"),
        ("datasets", "ImageNet", "verified"),
    ]
    assert table["papers"][2]["extraction_reason"] == "Not public."

    # Without a choice: the papers that have items.
    default = api.get(path, headers=headers).json()
    assert {p["title"] for p in default["papers"]} == {
        "Deep residual learning", "An image is worth 16x16 words"
    }  # fmt: skip


def test_only_my_papers_and_a_sane_list(api, new_user, database_url):
    headers = new_user()
    project, resnet, *_ = project_with_papers(api, headers, database_url)
    path = f"/projects/{project['id']}/compare"
    other = new_user()
    assert api.get(path, headers=other).status_code == 404
    elsewhere = paper(database_url, create(api, headers, name="Other")["id"], "Elsewhere")
    assert (
        api.get(path, params={"papers": f"{resnet},{elsewhere}"}, headers=headers).status_code
        == 404
    )
    assert api.get(path, params={"papers": "not-an-id"}, headers=headers).status_code == 422
    many = ",".join(str(uuid4()) for _ in range(31))
    assert api.get(path, params={"papers": many}, headers=headers).status_code == 422


def test_csv_keeps_evidence_and_cant_run_formulas(api, new_user, database_url):
    headers = new_user()
    project, resnet, vit, private = project_with_papers(api, headers, database_url)
    answer = api.get(
        f"/projects/{project['id']}/compare.csv",
        params={"papers": f"{resnet},{vit},{private}"},
        headers=headers,
    )
    assert answer.status_code == 200
    assert 'filename="clip-review-comparison.csv"' in answer.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(answer.text.lstrip("\ufeff"))))
    assert rows[0] == ["Paper", "Method", "Models", "Datasets", "Metrics", "Key findings",
                       "Limitations", "Note"]  # fmt: skip
    assert rows[1][0] == "Deep residual learning (2015)"
    assert rows[1][2] == "ResNet-152 (p.6); VGG-19 (p.3) (unverified)"
    assert rows[2][1].startswith("'=HYPERLINK")  # a value, not a formula
    assert rows[3][0] == "AdMat" and rows[3][-1] == "Not public."


def test_markdown_cells_cant_break_the_table(api, new_user, database_url):
    headers = new_user()
    project, resnet, vit, _ = project_with_papers(api, headers, database_url)
    answer = api.get(
        f"/projects/{project['id']}/compare.md",
        params={"papers": f"{resnet},{vit}"},
        headers=headers,
    )
    assert answer.status_code == 200
    lines = answer.text.splitlines()
    assert lines[0] == "# CLIP review: comparison"
    table = [line for line in lines if line.startswith("|")]
    # Header, separator, and one line per paper, each with 8 cells.
    assert len(table) == 4
    assert "ResNet-152 (p.6)<br>VGG-19 (p.3) (unverified)" in table[2]
    assert "a pipe" in table[3] and "\\| a pipe" in table[3]
    assert all(line.replace("\\|", "").count("|") == 9 for line in table)
