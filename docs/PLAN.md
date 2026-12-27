# Phase 3 plan: evidence-linked extraction

**Status: approved on 2026-12-27. Task 1: answer keys done, waiting for Gemini (busy). Task 2 done 2026-12-28 (database live on Supabase, API endpoints). Task 3 done 2026-12-28 (worker extraction). Task 4 tooling ready, waiting for the AI's daily reset. Tasks 5 and 6 built 2026-12-28 (paper page, corrections); checked with real AI items after the reset.** Earlier plans: [Phase 0](PLAN_PHASE0.md),
[Phase 1](PLAN_PHASE1.md), [Phase 2](PLAN_PHASE2.md).

## Goal

For each paper, the AI fills in eight fields: research problem, method, models, datasets,
metrics, findings, limitations, future work. Every item shows where it came from. Clicking
"source" opens the PDF at that page with the quote highlighted. Users can correct any item,
and their corrections survive re-processing.

## Your decisions (2026-12-27)

1. **Only public papers go to the free Gemini service.** A paper counts as public when it
   has an arXiv ID, OpenAlex lists a legal free copy, or its PDF is such a free copy. That
   holds even if the user uploaded the file: the paper itself is public. For other papers
   the Papers tab says "AI extraction needs a private AI setup", and no data is sent.
2. **Names printed only in tables** get a separate badge, "found on page (table)". Our code
   checks that the name is printed on the page the AI gave, and links to that spot. They are
   never styled as fully verified.
3. **You judge extraction on 2 papers you know well** (about 1 hour) before any prompt
   tuning. That gives the first real quality number.

## How it works

```
worker reads the PDF (Phase 2)
  └─ public paper?
       no  → papers.extraction = 'private'      ("needs a private AI setup")
       yes → quota left this month for the paper's owner?
               no  → 'over_quota'
               yes → already extracted for this file + prompt + model?  (cache)
                       yes → reuse the answer, no AI call
                       no  → ask Gemini (JSON schema answer)
                                └─ 429 / limit → try again later, the paper waits
             → check every quote against the page text   (quotes.py, Phase 0)
                 found exactly            → verified
                 a name on that page only → found_in_table
                 not found                → unverified (shown muted with a warning)
             → store the items with their quote's position on the page (Phase 2 lines)
             → keep user corrections (see below)
```

- **The status users see:** Queued → Finding PDF → Reading → **Extracting** → Ready, or the
  reason it stopped.
- **The cache** is keyed by file fingerprint, prompt version and model. The same PDF is never
  sent twice, even for another user.
- **Tokens** are logged for each paper: about 10–20k in and 3–6k out, from Phase 0.
- **Quota:** each user may extract a set number of papers a month. The number depends on the
  free tier's daily limit, which is shared by all users. Task 2 checks the current limit
  before setting it. Proposed: 20 papers a month.
- **Corrections:** a user can edit, add or remove an item. A corrected item is marked as the
  user's own. Re-processing replaces only the AI's items, never the user's. A removed AI item
  stays hidden after re-processing.
- **Wrong PDF warning** (found in Phase 2 testing): if an uploaded PDF's first pages don't
  contain the paper's title, the paper shows "This PDF may not be this paper", and nothing is
  extracted until the user confirms.

## Database changes

| Table | Change |
|---|---|
| `papers` | `status` gains `extracting`. New `extraction` (`none`, `private`, `over_quota`, `done`, `failed`) and `pdf_mismatch` (the title check) |
| `extractions` (new) | Cache: `sha256`, `prompt_version`, `model`, the raw answer, tokens in and out, created_at |
| `extracted_items` (new) | `paper_id`, `field`, `position`, `value`, `quote`, `page`, `section`, `evidence` (`verified`, `found_in_table`, `unverified`), where the quote is on the page (for the highlight), `origin` (`ai` or `user`), `hidden` |
| `llm_usage` (new) | Per user and month: papers extracted, tokens |

RLS: users see only items of their own papers. Only the worker and the API write.

## API

| Endpoint | Purpose |
|---|---|
| `GET /papers/{id}` | One paper, with status and extraction state |
| `GET /papers/{id}/items` | Its items, grouped by field, with evidence and positions |
| `POST /papers/{id}/items` | Add an item (the user's own) |
| `PATCH /items/{id}` | Edit the value (and optionally the quote and page; the quote is checked again) |
| `DELETE /items/{id}` | Hide an AI item, or delete a user's own item |
| `POST /papers/{id}/confirm-pdf` | "Yes, this PDF is this paper" after a mismatch warning |
| `GET /me/usage` | Gains papers extracted this month and the limit |

**Viewing free copies:** we don't store free copies (Phase 2 decision). To show one, the
website fetches it from its source and passes it through without saving it, because sites
like arXiv don't allow browsers to load their PDFs directly into another site.

## Screens

**Paper detail (screen 6, new).** Opened by clicking a paper's title in the Papers tab.

```
+------------------------------------------------------------------------------+
| ← Papers   Deep Residual Learning for Image Recognition       [⋮ Read again] |
|            He et al. · 2015 · arXiv · 10.48550/arxiv.1512.03385              |
|------------------------------------------+-----------------------------------|
|  PDF viewer (react-pdf)                  |  [All] [Verified only]            |
|  ‹ page 3 of 12 ›   − 100% +             |                                   |
|                                          |  RESEARCH PROBLEM                 |
|  ┌────────────────────────────────┐      |  Deeper networks are harder ...   |
|  │ ...                            │      |     p.1 source ✓                [✎]|
|  │ ██ highlighted quote ███████   │      |  METHOD                           |
|  │ ...                            │      |  Residual learning with ...       |
|  └────────────────────────────────┘      |     p.2 source ✓                [✎]|
|                                          |  MODELS                           |
|                                          |  ResNet-152   p.6 source (table)  |
|                                          |  VGG-19 (muted) ⚠ unverified      |
|                                          |  ...  [+ Add item]                |
+------------------------------------------+-----------------------------------+
     left ~55%                                  right ~45%, scrolls on its own
```

- Clicking "source" turns the PDF to that page and highlights the quote. The highlight is
  drawn from the line positions saved in Phase 2.
- Badges (shadcn `Badge`): ✓ verified; "table" for found_in_table; ⚠ unverified, with the
  text muted. Items the user wrote or corrected show "edited by you".
- Edit (✎) opens a small dialog: value, and optionally quote and page.
- States:
  - loading: skeletons on both sides;
  - empty: why there are no items (not read yet, private, over quota, extraction failed),
    with the matching button;
  - error: a message and Retry;
  - filled.
- At tablet width the two panes stack: fields first, PDF below.

**Papers tab (changed):** the status shows "Extracting…". The extraction state appears under
the status: "8 fields · 41 items", "AI extraction needs a private AI setup", or "Monthly limit
reached". Titles link to the paper detail.

## Tasks

Each task ends in something you can run and check.

| # | Task | What you can check |
|---|---|---|
| 1 | **Pick your 2 papers (you) and the baseline.** You choose 2 public papers from your own field. I run the current extraction on them, and you mark each item right, partly right or wrong (`eval/mark.py`, about 1 hour) | The first real quality number, per field |
| 2 | **Database, API and the Gemini limits.** The tables above; endpoints with tests; the free tier's current limits and data terms checked and written in DECISIONS; quota set | API tests pass; `GET /papers/{id}/items` answers on the live site (empty) |
| 3 | **Worker extraction.** Public check, quota, cache, Gemini call, quote check with the table badge, positions, statuses, 429 handling, PDF title warning. Tests use a fake AI client | A public paper becomes Ready with items in the database; a private one says why; the same file is not sent twice |
| 4 | **Table evidence and prompt check.** Measure on **new** papers only (your 2, plus 3 more I choose that were never used): quotes verified, found_in_table, unverified. Prompt changes only if the numbers ask for them, then measured again | A short report: quote rate before and after, tokens per paper |
| 5 | **Paper detail screen.** The split view above: PDF viewer with the highlight, fields with badges, free copies passed through, the 4 states | Click "source" → the right page with the quote highlighted |
| 6 | **Corrections.** Edit, add and remove; they survive "Read again"; usage shown in the Add dialog | Edit an item, press Read again: your edit is still there |
| 7 | **Phase check.** All steps on the live site; failures and timings written down; README and DECISIONS updated | You click through, then decide whether Phase 3 is done |

## Tests

- **Worker:** with a fake AI client: public and private papers; cache hit; quota reached;
  429 → waits; an invalid answer → failed with the reason; corrections kept after
  re-processing; the PDF title warning.
- **Quote check:** verified, table names, made-up quotes, the wrong page.
- **API:** only your own papers' items; edits are checked again; hide and delete.
- **Quality:** `eval/` after any prompt or model change (project rule).

## Not in this phase

Comparison table (Phase 4), entity merging and graph (Phase 5), a paid or private AI setup
(waits for a budget), and showing the human-check numbers publicly.
