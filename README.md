# ResearchGraph

ResearchGraph turns a set of research papers into a comparison table and knowledge graph
in which every extracted claim links back to the page and sentence it came from.
It is for students and researchers doing literature reviews, starting with computer science and ML.

**Status:** Phase 0 (setup and extraction test) is done, and Phase 1 is being planned. Only the base of the web app exists so far.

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
- [docs/PLAN.md](docs/PLAN.md): plan for the current phase
- [docs/EVAL_PHASE0.md](docs/EVAL_PHASE0.md): results of the extraction test
- [docs/DECISIONS.md](docs/DECISIONS.md): important decisions and the reasons for them

## Run the local services

You need Docker Desktop with about 4 GB of memory (Settings > Resources).

```bash
docker compose up -d redis                  # job queue
docker compose --profile grobid up -d       # job queue and GROBID
docker compose --profile grobid stop        # stop both
```

GROBID finds the sections of a paper. It can use up to 3 GB of memory, so stop it when you don't need it.
It is ready when http://localhost:8070/api/isalive shows `true`.

## Run the API

```bash
uv run --env-file .env uvicorn researchgraph_api.main:app --reload
```

Then open http://localhost:8000/health. It needs `SUPABASE_URL`, `SUPABASE_SECRET_KEY`,
`DATABASE_URL`, `ALLOWED_EMAILS` and `OPENALEX_API_KEY` in `.env`. `WEB_ORIGIN` (default
`http://localhost:3000`) is the website address allowed to upload PDFs from the browser. Database changes are in `supabase/migrations/`.

## Run the Python tests

You need [uv](https://docs.astral.sh/uv/), which manages Python packages.

```bash
uv sync                                            # install everything
docker compose --profile test up -d postgres-test  # empty database for the API tests
uv run pytest                                      # run the tests
uv run ruff check .  # check code style
```

- `packages/schema`: the shape of the data extracted from a paper. After changing it, run
  `uv run python -m researchgraph_schema.export` to update the JSON Schema file.
- `apps/api`: the web API. It checks who is signed in and that the data belongs to them.
- `apps/worker`: reads PDFs and checks that every quote is really in the paper.
- `eval`: tests the extraction against answer keys, which were written by Claude and not checked by a person. See [eval/README.md](eval/README.md).

## Configuration

Copy `.env.example` to `.env` and fill in the values. Never commit `.env`.
