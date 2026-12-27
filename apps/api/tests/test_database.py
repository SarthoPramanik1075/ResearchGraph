from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from researchgraph_api.config import Settings
from researchgraph_api.main import create_app

TABLES = [
    "edges",
    "entities",
    "entity_aliases",
    "extracted_items",
    "extractions",
    "llm_usage",
    "merge_rejections",
    "notes",
    "openalex_cache",
    "paper_files",
    "paper_texts",
    "papers",
    "projects",
    "worker_heartbeat",
]

# What our Supabase project runs (checked 2026-12-25). The test database must match,
# so tests behave like the real database. Update both together.
SUPABASE_POSTGRES_MAJOR = 17
SUPABASE_PGMQ_VERSION = "1.5.1"


def add_user(db):
    user_id = uuid4()
    db.execute("insert into auth.users (id) values (%s)", [user_id])
    return user_id


def add_project(db, owner_id):
    return db.execute(
        "insert into projects (owner_id, name) values (%s, 'Review') returning id", [owner_id]
    ).fetchone()[0]


def add_paper(db, project_id, **columns):
    columns = {"title": "A paper", "source": "id"} | columns
    names = ", ".join(columns)
    values = ", ".join(["%s"] * len(columns))
    return db.execute(
        f"insert into papers (project_id, {names}) values (%s, {values}) returning id",
        [project_id, *columns.values()],
    ).fetchone()[0]


def test_every_table_has_row_level_security(db):
    rows = db.execute(
        "select relname, relrowsecurity from pg_class where relnamespace = 'public'::regnamespace"
        " and relkind = 'r' order by relname"
    ).fetchall()
    assert rows == [(table, True) for table in TABLES]


def test_the_test_database_matches_supabase(db):
    version = db.execute("show server_version_num").fetchone()[0]
    assert int(version) // 10000 == SUPABASE_POSTGRES_MAJOR
    pgmq = db.execute("select extversion from pg_extension where extname = 'pgmq'").fetchone()
    assert pgmq == (SUPABASE_PGMQ_VERSION,)


@pytest.mark.parametrize("role", ["anon", "authenticated"])
def test_browser_roles_cannot_use_the_job_queue(db, role):
    allowed = db.execute("select has_schema_privilege(%s, 'pgmq', 'usage')", [role]).fetchone()[0]
    assert allowed is False


@pytest.mark.parametrize("role", ["anon", "authenticated"])
def test_browser_roles_cannot_read_any_table(db, role):
    db.execute(f"set role {role}")
    for table in TABLES:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with db.transaction():
                db.execute(f"select * from {table}")


def test_the_same_paper_cannot_be_added_twice_to_a_project(db):
    project = add_project(db, add_user(db))
    add_paper(db, project, doi="10.1109/cvpr.2016.90", arxiv_id="1512.03385")
    for duplicate in ({"doi": "10.1109/cvpr.2016.90"}, {"arxiv_id": "1512.03385"}):
        with pytest.raises(psycopg.errors.UniqueViolation):
            with db.transaction():
                add_paper(db, project, **duplicate)
    # Another project may have the same paper.
    add_paper(db, add_project(db, add_user(db)), doi="10.1109/cvpr.2016.90")


@pytest.mark.parametrize(
    "columns",
    [
        {"doi": "https://doi.org/10.1109/CVPR.2016.90"},
        {"doi": "10.1109/CVPR.2016.90"},
        {"arxiv_id": "1512.03385v1"},
        {"title": ""},
        {"source": "magic"},
    ],
)
def test_badly_formatted_papers_are_refused(db, columns):
    project = add_project(db, add_user(db))
    with pytest.raises(psycopg.errors.CheckViolation):
        add_paper(db, project, **columns)


def test_deleting_a_user_deletes_everything_they_own(db):
    user = add_user(db)
    project = add_project(db, user)
    paper = add_paper(db, project)
    db.execute(
        "insert into paper_files (paper_id, storage_path, sha256, size_bytes)"
        " values (%s, 'a/b.pdf', %s, 10)",
        [paper, "0" * 64],
    )
    db.execute("insert into notes (project_id, body) values (%s, 'Read again')", [project])
    db.execute("delete from auth.users where id = %s", [user])
    # Only this user's rows: other tests leave their own data in the same database.
    checks = {
        "projects": ("id", project),
        "papers": ("id", paper),
        "paper_files": ("paper_id", paper),
        "notes": ("project_id", project),
    }
    for table, (column, value) in checks.items():
        count = db.execute(f"select count(*) from {table} where {column} = %s", [value])
        assert count.fetchone()[0] == 0, table


def test_updated_at_changes_on_update(db):
    project = add_project(db, add_user(db))
    db.execute("update projects set updated_at = now() - interval '1 day' where id = %s", [project])
    db.execute("update projects set name = 'Renamed' where id = %s", [project])
    newer = db.execute(
        "select updated_at > created_at - interval '1 hour' from projects where id = %s", [project]
    ).fetchone()[0]
    assert newer


def test_health_reports_a_working_database(database_url):
    settings = Settings("https://example.supabase.co", database_url, frozenset())
    with TestClient(create_app(settings)) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}
