# ResearchGraph

ResearchGraph turns a set of research papers into a comparison table and knowledge graph
in which every extracted claim links back to the page and sentence it came from.
It is for students and researchers doing literature reviews, starting with computer science and ML.

**Status:** Phases 0 and 1 are done and online, invite-only: accounts, projects, paper search and import, PDF upload, notes. Phase 2 (reading PDFs in the background: text, positions, sections, free open-access PDFs) is done; the worker runs on the developer's Mac. Phase 3 (evidence-linked extraction) is being planned.

## Run the web app

You need Node.js 22 and pnpm 9, a filled-in `.env` (see Configuration), and the API running
(see Run the API), because signing in asks the API whether you are invited.

```bash
pnpm install
pnpm dev
```

Then open http://localhost:3000 and sign in. These pages exist only while developing:

- http://localhost:3000/dev/theme: theme colours and fonts
- http://localhost:3000/dev/states: loading, empty and error states

## Documents

- [CLAUDE.md](CLAUDE.md): project brief, scope and tech stack
- [docs/PLAN.md](docs/PLAN.md): plan for the current phase (Phase 3); earlier phases in docs/PLAN_PHASE0–2.md
- [docs/EVAL_PHASE0.md](docs/EVAL_PHASE0.md): results of the extraction test
- [docs/DECISIONS.md](docs/DECISIONS.md): important decisions and the reasons for them
- [docs/DEPLOY.md](docs/DEPLOY.md): how to put the website and API online

## Run the API

```bash
uv run --env-file .env uvicorn researchgraph_api.main:app --reload
```

Then open http://localhost:8000/health. It needs `SUPABASE_URL`, `SUPABASE_SECRET_KEY`,
`DATABASE_URL`, `ALLOWED_EMAILS` and `OPENALEX_API_KEY` in `.env`. `WEB_ORIGIN` (default
`http://localhost:3000`) is the website address allowed to upload PDFs from the browser. Database changes are in `supabase/migrations/`.

## Run the worker

The worker reads PDFs in the background. It runs on your own computer (see docs/DECISIONS.md):

```bash
uv run --env-file .env python -m researchgraph_worker
```

It needs `DATABASE_URL`, `SUPABASE_URL` and `SUPABASE_SECRET_KEY` in `.env`. It checks for new
papers every 5 seconds and prints each paper it reads. Press Ctrl-C once to stop after the
current paper, twice to stop at once. While it is off, papers wait as "Queued"; nothing is lost.
For papers without an upload it looks for a legal free PDF (arXiv, then repositories, then
publishers). Reading itself takes under 2 seconds per paper; downloads depend on the internet,
and on an unstable connection the worker keeps retrying instead of failing papers.

Phase 2 check (reads the 10 eval papers, no internet needed): `uv run python -m eval.phase2_check`.
Section accuracy: `uv run python -m eval.score_headings`.

## Run the Python tests

You need [uv](https://docs.astral.sh/uv/), which manages Python packages.

```bash
uv sync                                            # install everything
scripts/test-db.sh                                 # prepare the test database (PostgreSQL 17 + pgmq)
uv run pytest                                      # run the tests
uv run ruff check .  # check code style
```

The tests use the local PostgreSQL 17 from the EnterpriseDB installer, with pgmq 1.5.1 (the same
versions as Supabase). Set `TEST_DATABASE_URL` in `.env` first; see `.env.example`.

- `packages/schema`: the shape of the data extracted from a paper. After changing it, run
  `uv run python -m researchgraph_schema.export` to update the JSON Schema file.
- `apps/api`: the web API. It checks who is signed in and that the data belongs to them.
- `apps/worker`: the background worker. Reads PDFs (text, page sizes, line positions,
  section headings), finds free PDFs, and checks that every quote is really in the paper.
- `eval`: tests the extraction against answer keys, which were written by Claude and not checked by a person. See [eval/README.md](eval/README.md).

## Configuration

Copy `.env.example` to `.env` and fill in the values. Never commit `.env`.

## Licence

ResearchGraph is free software under the [GNU Affero General Public License v3.0](LICENSE)
(AGPL-3.0). You may use, change and share it, but if you run a changed version for other people,
for example as a website, you must offer them its source code under the same licence.
We use AGPL-3.0 because [PyMuPDF](https://pymupdf.readthedocs.io/), which reads the PDFs,
is licensed under it.
