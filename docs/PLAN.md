# ResearchGraph: Phase 0 plan (spike + setup)

## Context

The project folder is empty. Phase 0 must deliver two things before any product feature:

1. **A UI foundation**, so every later screen looks and behaves the same.
2. **An honest answer to the riskiest question:** can an LLM extract evidence-linked fields accurately enough, at an acceptable cost?

Phase 0 ends with a report. Phase 1 does not start until you approve it.

**Your decisions:** Claude as LLM; hosted Supabase dev project (your Mac has 8 GB RAM); you choose and label the test papers; OpenAlex sign-up waits for Phase 1.

**Not in Phase 0:** login, database tables, FastAPI routes, background jobs, PDF viewer, OpenAlex.

Approving this plan also approves the wireframe below. After approval, Task 1 saves this plan as `docs/PLAN.md`.

## App shell wireframe

```
+--------------------+--------------------------------------------------+
| ResearchGraph      | [ Search papers... (off until Phase 1) ] [◐] [U] |
|--------------------+--------------------------------------------------|
| PROJECTS       [+] | Project title                                    |
|  No projects yet   | [ Papers ] [ Compare ] [ Graph ] [ Notes ]       |
|                    |--------------------------------------------------|
|                    |                                                  |
|                    |                  (icon)                          |
|                    |              No papers yet                       |
|--------------------|      One line: what to do next                   |
| Tools Directory    |          [ Action button ]                       |
| Settings           |                                                  |
+--------------------+--------------------------------------------------+
  Sidebar ~240px       Main area, readable maximum width
```

- **Parts (shadcn/ui):** Sidebar, Tabs, Button, Input, DropdownMenu, Skeleton, Card, Badge; lucide icons.
- **`[◐]`** switches light / dark / system. **`[U]`** is an empty user menu until Phase 1.
- **Tablet width:** the sidebar collapses behind a menu button.
- **Look:** neutral greys, colours from shadcn preset `b3ub6UfsP2` (see `DECISIONS.md`), 16px body text, Space Grotesk headings.
- Features that don't exist yet are disabled and labelled. No fake projects or papers.

## Tasks, in order

Who: **You** = only you can do it. **Claude** = I build it, then you check it.

### 1. Repository and docs (Claude)
- **Why:** Git records every change, so mistakes can be undone.
- **Files:** `CLAUDE.md` (copy of your upload), `docs/PLAN.md`, `docs/DECISIONS.md`, `README.md`, `.gitignore`, `.env.example`
- This folder is the repo root. `DECISIONS.md` records your choices above and the PyMuPDF licence question.
- **Check:** `git status` is clean, and `git check-ignore .env` prints `.env`.
- **Understand first:** commit, branch, and why secrets never go into Git.

### 2. Tools and accounts (You)

Install the missing tools:
```bash
brew install uv supabase/tap/supabase anthropics/tap/ant
```
`uv` manages Python packages; `supabase` manages the database; `ant` is Anthropic's command-line tool.

**Supabase**
1. Go to supabase.com, choose *Start your project*, and sign in with GitHub.
2. Create an organisation on the Free plan.
3. Create a project named `researchgraph-dev` in the region nearest you. Save the database password in a password manager.
4. Open *Settings > API Keys*. Copy the project URL, **publishable** key and **secret** key into `.env`.
   - Publishable: safe in a browser. Secret: server only, because it bypasses the access rules.
   - Ignore the older `anon` and `service_role` keys; Supabase is retiring them.
5. Run `supabase login`.

**Claude API** (separate account and billing from a claude.ai chat plan)
1. In your own terminal, run `ant auth login`. Create a Console account in the browser when asked. No key needs copying.
2. In the Console's Billing page, add a small prepaid amount (about $10) and leave auto-reload off.
3. Alternative: create a key at platform.claude.com/keys/api-keys and set `ANTHROPIC_API_KEY` in `.env`. The deployed app will need a key later.
- If Claude Code ever warns that its own login is expiring, run `/login` first. Otherwise it may switch to this Console account and bill it.

Never paste keys into this chat.
- **Check:** `supabase projects list` shows your project; `ant models list` shows models (free).
- **Understand first:** an API key works like a password that can spend money.

### 3. Frontend base and theme (Claude)
- **Why:** shadcn/ui copies component code into your repo, so you own it and can read it.
- **Files:** `apps/web/` (Next.js, TypeScript, Tailwind, shadcn/ui), `app/globals.css` (colour variables), `components/theme-provider.tsx`, `components/theme-toggle.tsx`, root `pnpm-workspace.yaml`
- **Run:** `pnpm install`, then `pnpm --filter web dev`
- **Check:** open http://localhost:3000, switch themes, refresh. The choice is kept with no flash of the wrong colours.
- **Understand first:** React component, props, and how CSS variables make dark mode work.

### 4. App shell (Claude)
- **Files:** `components/layout/{app-sidebar,top-bar,project-tabs}.tsx`; pages for dashboard, tools and settings; `app/projects/[projectId]/{layout,papers,compare,graph,notes}`
- A development-only page, `/dev/shell`, shows the project tabs, since no real project exists yet. It returns 404 in production.
- **Check:** click every sidebar item and tab, use the Tab key to move around, and narrow the window to tablet width.
- **Understand first:** App Router: folders become URLs, and a `layout` wraps the pages inside it.

### 5. Empty, loading and error states (Claude)
- **Why:** every later screen needs these, so we build them once.
- **Files:** `components/states/{empty-state,loading-state,error-state}.tsx`, `app/error.tsx`, `app/not-found.tsx`, `/dev/states`
- **Check:** `/dev/states` shows each one in both themes, and the retry button responds. `pnpm --filter web lint` and `build` pass.
- **Understand first:** a screen is a function of its state: loading, empty, error or filled.

### 6. Local services (Claude; you start Docker Desktop)
- **Files:** `docker-compose.yml` with Redis and GROBID (`grobid/grobid:0.9.1-crf`, the light ~500 MB image)
- **Memory:** GROBID's docs suggest about 4 GB for full papers, half your RAM. It gets its own compose profile, so it runs only when asked. Close heavy apps first.
- **Run:** `docker compose up -d redis`, then `docker compose --profile grobid up -d`
- **Check:** Redis answers `PONG`; http://localhost:8070/api/isalive returns `true`; one real PDF converts without a memory crash. Then stop GROBID.
- If it can't run reliably, I report that and we choose an alternative before Phase 2. Nothing else in Phase 0 depends on it.
- **Understand first:** image versus container, and ports.

### 7. Extraction schema and quote checker (Claude)
- **Files:** `packages/schema/` (Pydantic models + generated JSON Schema), `apps/worker/` (PDF text, `verify_quote`, tests), root `pyproject.toml` (uv workspace, Python 3.12)
- **Fields:** research problem, method, models, datasets, metrics, findings, limitations, future work. Each is a list of `{value, quote, page, section}`. An empty list means "not found".
- **Our code decides `verified`, never the LLM.** The checker normalises spaces, line-break hyphens and ligatures, then searches the page text. It does not accept loose paraphrases.
- **Check:** `uv run pytest` passes, including tests for an invented quote, a wrong page and a word split across lines.
- **Understand first:** what a schema is, and why we check quotes ourselves.

### 8. Papers and answer key (You; start any time after Task 7)
> **Changed on 2026-12-18:** five papers and five fields, with the keys written by Claude. Tasks 9 and 10 use two papers for tuning and three for the test. See `docs/DECISIONS.md`.

- Pick 10 CS/ML papers you know, with varied layouts. Put the PDFs in `eval/papers/`, which Git ignores for copyright reasons.
- Fill in one file per paper in `eval/gold/`, from a template I provide, **before** seeing any LLM output. Include common aliases for names.
- Expect several hours of reading. Label 2 papers first, so we can fix an unclear template early.
- **Check:** `uv run python -m eval.check_gold` confirms every file is complete and every quote is in its PDF.
- **Understand first:** if you see the LLM's answers first, they bias yours.

### 9. Extraction run (Claude; you approve the spending)

> **Changed on 2026-12-19:** the test runs on Google Gemini's free tier instead of `claude-opus-5-5`, because there is no budget for API credit. See `docs/DECISIONS.md`.

- **Files:** `apps/worker/.../llm/{base,anthropic_client}.py` (thin wrapper), a versioned prompt, `eval/run.py`
- **Model:** `claude-opus-5-5` ($4 input / $20 output per million tokens), with schema-constrained output through the official SDK.
- **Estimated cost:** roughly $0.20–0.30 per paper, so $2–3 for all ten. This is a guess from typical paper length. I'll count the real input tokens and show you an estimate before the first run.
- Results are cached by file hash + model + prompt + schema version, so nothing is paid for twice.
- Refusals, cut-off answers and errors are recorded as failures, never hidden.
- Tune the prompt on 3 papers only. Run the other 7 once at the end, as the fair test.
- **Check:** run one paper, then open its result and compare three quotes with the PDF.
- **Understand first:** tokens, and why we test on papers we didn't tune on.

### 10. Score and report, then STOP (both)
- **Files:** `eval/score.py`, `docs/EVAL_PHASE0.md`
- Names (models, datasets, metrics) are scored automatically against your key and aliases. For prose fields, you mark each value correct, partial or wrong in a generated CSV.

| Measure | Question it answers | Proposed target |
|---|---|---|
| Quote verified | Is the quote really in the PDF? | 95% or more |
| Precision | Of the values extracted, how many are right? | 85% or more |
| Recall | Of the values in your key, how many were found? | 75% or more |
| Tokens and cost per paper | Is this affordable? | Report only |

- The report gives results per field, the tuning and test papers separately, and the worst failures. Seven test papers show a direction, not proof.
- If results are weak, we discuss the prompt, a different model or fewer fields before Phase 1.

## Order and timing

Tasks 1–5 fill about week 1, and 6–10 about week 2, at 20 hours per week. Your labelling is the likeliest cause of delay, so start choosing papers now. I stop after each task so you can check it. Each task gets its own branch and small commits.

## Final verification

1. `pnpm --filter web lint` and `pnpm --filter web build` pass.
2. `uv run pytest` passes.
3. You click through the shell, `/dev/shell` and `/dev/states` in both themes.
4. Redis and GROBID checks pass, or the GROBID problem is written down.
5. Re-running the eval uses the cache and makes no new API calls.
6. `git ls-files` shows no `.env` file and no PDFs.
7. You have read `docs/EVAL_PHASE0.md` and decided whether Phase 1 starts.

## Parked for later phases

- Basic per-user limit when extraction goes live (Phase 3, not 7).
- Cache extraction by file hash rather than DOI, because versions have different pages.
- PyMuPDF's AGPL licence: decide on a public repo before the first deployment (Phase 1).
- GROBID hosting cost (Phase 2); demo papers need licences that allow redistribution (Phase 6).
