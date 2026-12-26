# ResearchGraph — Project Brief for Claude Code

This file is the source of truth for the project. Read it at the start of every session.
If anything in a request conflicts with this file, stop and ask me before proceeding.

## 1. What we are building

ResearchGraph is a web platform that turns a set of research papers (computer science / ML first)
into an **evidence-linked comparison and knowledge graph**: every extracted claim links back to the
page and sentence it came from.

- **Who it is for:** a master's/PhD student or researcher doing a literature review of 20–100 papers.
- **Why it exists:** today researchers juggle Google Scholar, Zotero, PDFs and spreadsheets.
  ResearchGraph keeps search, extraction, comparison and the graph in one project.
- **What it is NOT (v1):** a citation manager, a task manager, a global knowledge graph,
  or a tool that declares research gaps "novel".
- **Context:** I am a solo developer building this as a portfolio project for real users.
  About 20 hours per week. Keep everything simple enough for one person to maintain.

## 2. Core principle: evidence first

1. Every extracted field stores: `value`, `page`, `quote` (the exact supporting text), `section` (if known).
2. A field whose `quote` cannot be found in the parsed PDF text is **rejected or marked unverified**. Never show it as fact.
3. Every graph edge and comparison cell links back to the evidence.
4. Users can correct any extracted field. Corrections survive re-processing.
5. Never invent data to make the UI look full. Empty is better than wrong.

## 3. Scope

### v1 (build this)
- Accounts (sign up, log in, log out, delete account)
- Projects: a project holds papers, notes, tags
- Paper search via OpenAlex (keywords, year range, publication type) → add to project
- Import by DOI, arXiv ID, or BibTeX file; export project as BibTeX
- PDF upload; automatic fetch of legal open-access PDFs (arXiv, OpenAlex OA links)
- Background parsing of PDFs (PyMuPDF for text, page coordinates and section headings)
- Structured extraction per paper: research problem, method, models/architectures, datasets,
  evaluation metrics, key findings, limitations, future work — each with evidence (see §2)
- Evidence viewer: click a field → PDF opens at that page with the quote highlighted
- Comparison table across selected papers (method, models, datasets, metrics, findings, limitations); export CSV and Markdown
- Entity merging: "CLIP", "CLIP ViT-L/14", "contrastive language-image pre-training" map to one canonical entity with aliases
- Project knowledge graph: nodes = paper, method, model, dataset, metric; edges carry evidence
- Static research tools directory (~40 tools) with categories, filters (free / AI-powered), detail page with last-verified date and official link
- Public demo project viewable without login
- Per-user quotas, error states, monitoring, privacy policy

### v2 (do NOT build until v1 ships)
Semantic search within a project, related-paper recommendations (Semantic Scholar),
limitations/future-work aggregation ("possible gaps — verify yourself"), publication trend charts,
research workflow guide.

### Out of scope
Task/milestone management, full citation manager, global cross-project graph,
conflicting-findings detection, author graph, numerical results comparison.

## 4. Tech stack (do not change without asking me)

| Layer | Choice |
|---|---|
| Frontend | Next.js (App Router) + TypeScript |
| UI components | Tailwind CSS + shadcn/ui + lucide-react icons |
| Graph view | Cytoscape.js |
| PDF viewer | react-pdf (PDF.js) |
| Backend API | FastAPI (Python 3.11+), Pydantic models |
| Background jobs | Postgres queue (pgmq / Supabase Queues), one worker process |
| Database | Postgres + pgvector (via Supabase) |
| Auth + file storage | Supabase Auth + Supabase Storage |
| PDF parsing | PyMuPDF (text, positions, heading detection for sections) |
| LLM | One hosted LLM API with JSON-schema output, behind a thin `llm/` wrapper so the provider can be swapped |
| Local dev | Hosted Supabase dev project + Supabase CLI; local PostgreSQL 17 (EnterpriseDB installer) with pgmq for tests. No Docker |
| Hosting | Vercel (frontend); Render (API); worker on the developer's Mac until 5 real users, then a small paid server |

Rules:
- No Neo4j, no separate vector DB, no Redis, no Docker, no microservices, no Kubernetes, no LangChain-style frameworks.
- Licence: AGPL-3.0 (PyMuPDF requires it). Every dependency must be compatible with it.
- Graph = Postgres tables (`entities`, `entity_aliases`, `edges` with `evidence_id`).
- Secrets only in `.env` files that are git-ignored. Provide `.env.example`.

## 5. Repository layout

```
researchgraph/
  apps/web/          # Next.js frontend
  apps/api/          # FastAPI app (routes, services, models)
  apps/worker/       # background worker: parsing, extraction, entity merging
  packages/schema/   # extraction JSON schema shared by api + worker
  eval/              # test set of papers + script that scores extraction accuracy
  docs/              # PLAN.md, decisions log, API notes
  CLAUDE.md
```

## 6. External APIs — limits to respect

- **OpenAlex:** API key required. Free key has a small daily budget; list queries cost more than single lookups.
  Always: cache responses, use `per_page=100`, batch DOI lookups, handle 429 with backoff.
- **Semantic Scholar (v2 only):** individual key ≈ 1 request/second. Queue + cache. Must show attribution when displaying its data.
- **LLM:** cache extraction by DOI or file hash — never process the same paper twice. Log tokens per paper. Enforce a per-user monthly quota.

## 7. UI plan

### When UI is built
UI is built **inside every phase, together with the backend for that feature** (vertical slices),
never "all at the end". Each phase ends with a feature a user can click through in the browser.
Phase 0 sets up the design foundation so later screens stay consistent.

### Design rules
- Desktop-first (researchers work on laptops); usable down to tablet width. No mobile app.
- Clean, calm, academic look: neutral background, one accent color, generous whitespace,
  readable body text (16px), monospace only for IDs/DOIs.
- Use shadcn/ui components everywhere (Button, Card, Table, Tabs, Dialog, Sheet, Badge, Skeleton, Toast). Do not hand-build what shadcn provides.
- Light and dark mode via CSS variables from day one.
- **Every screen must have 4 states:** loading (skeleton), empty (explains what to do next + a button),
  error (plain message + retry), and filled.
- Long jobs (parsing, extraction) show live per-paper status: queued → parsing → extracting → done / failed (with reason).
- Evidence is always one click away: any extracted value shows a small "source" link → evidence viewer.
- Unverified fields are visually distinct (e.g. muted with a warning badge), never styled like verified ones.

### App layout
- Left sidebar: Projects list, Tools Directory, Settings.
- Top bar: global paper search, user menu.
- Project page uses tabs: **Papers · Compare · Graph · Notes**.

### Screens (and the phase they are built in)

| # | Screen | Purpose | Phase |
|---|---|---|---|
| 1 | Landing page | Explain the product, link to demo project, sign up | 6 |
| 2 | Sign up / Log in | Supabase auth | 1 |
| 3 | Dashboard | List of projects, "New project" button | 1 |
| 4 | Project › Papers tab | Table of papers with processing status; add via search, DOI/arXiv, BibTeX, PDF upload | 1–2 |
| 5 | Search dialog/page | OpenAlex results with filters; "Add to project" | 1 |
| 6 | Paper detail (split view) | Left: PDF viewer. Right: extracted fields with evidence links + edit button | 3 |
| 7 | Project › Compare tab | Choose papers → comparison table; each cell links to evidence; export | 4 |
| 8 | Project › Graph tab | Cytoscape graph; filter by node type; click node → side panel with linked papers and evidence | 5 |
| 9 | Entity merge panel | Review suggested merges, accept/reject | 5 |
| 10 | Project › Notes tab | Simple notes + tags | 1 |
| 11 | Tools Directory | Grid of tools, category + free/AI filters, search | 6 |
| 12 | Tool detail | Purpose, features, pricing model, last-verified date, official link, alternatives | 6 |
| 13 | Settings | Profile, usage/quota, delete account | 7 |

Before coding any new screen: describe its layout in a short text wireframe (regions and components)
and wait for my OK.

## 8. Development phases

0. **Spike + setup (weeks 1–2):** repo, docker-compose, Supabase, Next.js + shadcn base layout with sidebar, theme.
   Write the extraction JSON schema. Build `eval/`: run extraction by script on ~10 papers I provide, report field accuracy and tokens per paper.
   **Stop and report results before Phase 1.**
1. **Foundation (weeks 3–6):** auth, projects, OpenAlex search, DOI/arXiv/BibTeX import, PDF upload + storage, notes. Deploy.
2. **Parsing pipeline:** worker with a Postgres queue, PyMuPDF text + positions + headings, open-access PDF lookup, status updates in the Papers tab.
3. **Extraction (weeks 7–11):** evidence-linked extraction, quote verification, paper detail split view, user corrections.
4. **Comparison (weeks 12–14):** compare tab, exports.
5. **Graph (weeks 15–18):** entity merging, graph tab, merge panel.
6. **Directory + landing (weeks 19–21):** tools directory, landing page, demo project.
7. **Hardening (weeks 22–24):** quotas, error tracking, backups, privacy policy, README + technical write-up.

## 9. How to work with me

- **Plan before code.** For each phase: write the plan into `docs/PLAN.md` (tasks, files, DB changes, API endpoints, screens), then wait for my approval.
- **One phase at a time.** Do not start the next phase until I confirm the current one works.
- **Small steps.** Break work into tasks that each end in something runnable. Run it, then tell me how to test it myself.
- **Explain decisions.** I want to learn, not just receive code. For each non-obvious choice, give one or two sentences of reasoning. Record important decisions in `docs/DECISIONS.md`.
- **Challenge me.** If a request of mine is a bad idea or out of scope, say so and explain why before doing anything.
- **Ask when unsure.** Don't guess API keys, provider choices, or design preferences.
- **Tests:** backend services get pytest tests; extraction quality is measured with `eval/` after any prompt or model change.
- **Git:** small commits with clear messages, one feature per branch. Never commit secrets.
- **Never** fake data, mock results in production code, or silence errors to make something "work".
