# Phase 2 plan: reading PDFs in the background

**Status: approved on 2026-12-25, with two changes (tests match Supabase's Postgres and pgmq; you check all 10 heading answer keys). Tasks 1–4 are done; Task 5 is built.** Earlier plans: [Phase 0](PLAN_PHASE0.md), [Phase 1](PLAN_PHASE1.md).

**Order:** Phase 1 is deployed and confirmed (2026-12-26). Task 1 done 2026-12-26; Task 2 done 2026-12-27 (a real upload became Ready; after the lid was closed, the worker reconnected by itself). Task 3 built 2026-12-27, waiting for your check. The paused banner shows only when papers in this project wait; "Find free PDF" in the ⋮ menu comes with Task 4. Task 3 confirmed 2026-12-27. Task 4 built 2026-12-27; a real paper got a free copy. Task 5 built 2026-12-27: heading answer keys checked first, then the detector (100% precision, 98% recall on the 10 papers; see DECISIONS).

## Goal

At the end, every paper is read automatically in the background. The Papers table shows each paper's progress live: **Queued → Finding PDF → Reading → Ready**, or **Failed** with the reason and a Retry button. Papers that are legally free online get their PDF without an upload.

"Read" means we store, for Phase 3:
- **the text of every page**, so a quote can be checked against the exact page;
- **page sizes and the position of every line**, so a quote can be highlighted even when we don't keep the PDF;
- **the sections** (Introduction, Method, Results…), found from the headings, and **left empty when unsure**.

**Not in this phase:** the LLM and extracted fields, the evidence viewer (both Phase 3), a server for the worker (it runs on your Mac until 5 real users).

## Decisions already made (2026-12-25)

All recorded in [DECISIONS.md](DECISIONS.md), and CLAUDE.md is updated.

| Decision | Short reason |
|---|---|
| **Licence AGPL-3.0, keep PyMuPDF** | Already working; the repo is public anyway. `LICENSE` added |
| **Job queue: pgmq (Supabase Queues)**, not Redis + arq, not procrastinate, not a hand-built table | Has SKIP LOCKED claiming, a read counter for the retry limit, and a visibility timeout that brings stuck jobs back by itself. Plain SQL, so "mark Queued + add job" is one transaction |
| **Worker on your Mac**; paid server at 5 real users; demo project processed in advance | No free host can run it without a card |
| **No GROBID, no Docker**; sections from PyMuPDF heading detection | GROBID needs ~3 GB of your 8 GB |
| **Free PDFs aren't stored**; text, fingerprint, page sizes and line positions are | 1 GB of storage; the Phase 3 viewer fetches the PDF on demand and checks the fingerprint |
| **Free PDFs only from legal open-access copies**, arXiv first, then repositories, then publishers; rate-limited | Legal and polite |

## How the queue works

```
API: paper added / PDF uploaded
  └─ one transaction: papers.status = 'queued'  +  pgmq.send('papers', {paper_id})

Worker on your Mac, in a loop:
  pgmq.read('papers', visibility = 10 min, 1 job)     ← every 5 s when idle
    │   (SKIP LOCKED inside: two workers never get the same job)
    ├─ read counter > 3?  → paper Failed (last reason), archive the job
    ├─ do the work: find PDF → read pages → find headings → store
    ├─ success → paper Ready, delete the job
    └─ error   → save the reason; the job comes back after its timeout (retry)

Mac sleeps mid-job → the 10 minutes run out → the job is visible again → taken
again when the worker is back. Work is safe to repeat: text is stored by fingerprint.
```

- **Heartbeat:** the worker writes "alive" every 30 seconds. If it hasn't for 2 minutes, the Papers table says processing is paused.
- **Reconnects:** after sleep or a network drop, the worker reconnects to the database instead of crashing.
- **Never twice:** text is stored by the file's fingerprint (sha256). The same PDF in two projects or for two users is read once.

## Finding free PDFs

1. **arXiv**: if the paper has an arXiv ID, download `export.arxiv.org/pdf/<id>`, at most one request every 3 seconds.
2. **Repositories**: OpenAlex's open-access locations from repositories (such as PubMed Central or a university repository).
3. **Open-access publisher copies** that OpenAlex lists.

Rules for every download:
- A clear User-Agent, one request per second per site, at most 20 MB.
- The file must really be a PDF. Many links lead to a web page instead.
- If nothing works: **"No free PDF found"** with an Upload button. Never guessed or faked.

Papers added before Phase 2 get a "Find free PDF" action in their ⋮ menu. OpenAlex single lookups are free.

In Phase 2, **Open** for a free paper opens the original free copy (for example on arXiv). In Phase 3 the viewer fetches it through our backend, checks the fingerprint, and falls back to the stored text and quote with a clear message if the file changed or is gone.

## Finding sections (heading detection)

PyMuPDF gives the size, boldness and position of every piece of text. A line counts as a heading when several signs agree:
- larger or bolder than the body text;
- numbered (`3`, `3.1`, `III.`) or a common heading name (Abstract, Introduction, Related Work, Method, Experiments, Results, Discussion, Conclusion, Limitations, References);
- short, on its own line.

When the signs disagree, **no section is stored** for that part.

**How we measure it:** I write the true headings of all 10 eval papers in an answer key **before** writing or tuning the detector, so the key isn't shaped by what the detector finds. You check all 10. The script reports how many headings were found, how many were wrong, and how many were missed (precision and recall). It also checks again that every gold quote is found on its right page in the stored text.

## Database changes

| Table | Change |
|---|---|
| `papers` | + `status` (`none`, `queued`, `fetching`, `reading`, `ready`, `failed`), `status_reason`, `status_changed_at`, `oa_locations` (OpenAlex's free links, saved when the paper is added) |
| `paper_files` | `storage_path` may be empty for free PDFs; + `source_url`, `origin` (`upload` or `open_access`). Every row keeps `sha256` |
| new `paper_texts` | `sha256` (key), `page_count`, `pages` (text, width and height of each page), `lines` (position and text range of each line), `sections` (name, page, position), `parser_version`, `created_at` |
| new `worker_heartbeat` | `last_seen` |
| pgmq | queue `papers` (Supabase Queues, enabled in a migration) |

- Size: about 100–150 KB per paper including line positions. Thousands of papers fit in the free 500 MB.
- `paper_texts` rows are deleted when no paper uses that fingerprint any more, like stored files.
- Phase 3 adds `extracting` to `status`.

## API changes

| Endpoint | Change |
|---|---|
| `GET /projects/{id}/papers` | Each paper also has `status`, `status_reason`, `page_count`, `section_count` |
| `POST /papers/{id}/process` | **New.** Retry, Read again, or Find free PDF |
| `GET /processing` | **New.** Is the worker online, and how many of my papers wait? |
| Adding a paper, uploading or replacing a PDF | Also queue the paper (one transaction) |
| Removing a PDF or paper | Also clean up text nothing uses any more |

## Screen: Papers tab (changed)

Approving this plan approves this layout.

```
┌──────────────────────────────────────────────────────────────────────────┐
│ ⚠ Processing is paused: the processing computer is offline.             │ ← only when
│   Your papers will be read when it's back.                               │   worker is off
├──────────────────────────────────────────────────────────────────────────┤
│ [Filter by title or tag...]                [Export BibTeX] [+ Add papers]│
├─────────────────────┬──────────┬──────┬───────┬──────┬──────────────────────┬─┤
│ Title               │ Authors  │ Year │ Tags  │ PDF  │ Status               │⋮│
├─────────────────────┼──────────┼──────┼───────┼──────┼──────────────────────┼─┤
│ Deep Residual Lear… │ He, Zha… │ 2016 │ cnn   │ Open │ ● Ready · 12 pages   │⋮│
│                     │          │      │       │      │   · 9 sections       │ │
│ Attention Is All …  │ Vaswani… │ 2017 │       │ Open │ ◌ Reading…           │⋮│
│ BERT: Pre-training… │ Devlin…  │ 2019 │       │  –   │ ◌ Finding PDF…       │⋮│
│ Some Paywalled Pap… │ Smith…   │ 2021 │       │ Add  │ No free PDF found    │⋮│
│                     │          │      │       │      │ [Upload one]         │ │
│ Old Scanned Paper   │ Lee…     │ 2009 │       │ Open │ ✕ Failed: no text    │⋮│
│                     │          │      │       │      │   (a scan) [Retry]   │ │
└─────────────────────┴──────────┴──────┴───────┴──────┴──────────────────────┴─┘
```

- Status uses shadcn `Badge`; the reason is plain text under it, never hidden in a tooltip.
- **"Ready · no sections"** is muted, so it doesn't look as complete as a paper with sections.
- **Live updates:** while any paper is waiting or being read, the page checks again every 5 seconds, and stops when all are done.
- ⋮ menu gains "Read again" and, for older papers, "Find free PDF".
- Loading, empty and error states stay as they are.

## Tasks, in order

Each task ends in something you can run and check. The first ones need little internet.

| # | Task | What you can check |
|---|---|---|
| 1 | **Database and API:** the changes above; pgmq on Supabase; adding or uploading queues a paper; Retry endpoint. Tests move to the PostgreSQL **17** already on the Mac (EnterpriseDB installer; Supabase runs 17.12) with **pgmq 1.5.1** installed in the test database, the same version Supabase offers. `docker-compose.yml` is removed | API tests pass without Docker; a test fails if the test database's Postgres or pgmq version differs from Supabase's; a new upload shows "Queued" |
| 2 | **Worker, part 1:** the loop, retry limit, timeout recovery, heartbeat, reconnects; read uploaded PDFs: page text, page sizes, line positions. One command starts it | Upload a PDF, start the worker: the paper becomes Ready with its page count. Close the lid mid-job: it finishes after waking |
| 3 | **Papers tab:** status column, live updates, reasons, Retry and Read again, the "paused" banner | Watch Queued → Reading → Ready in the browser; stop the worker and see the banner |
| 4 | **Free PDFs:** save OpenAlex's open-access links; arXiv → repositories → publishers; PDF check; rate limits; keep text, link and fingerprint only | Add ResNet by arXiv ID without uploading: it becomes Ready on its own; a paywalled paper shows "No free PDF found" |
| 5 | **Sections:** first the heading answer key for all 10 eval papers, which you check; only then the heading detection and the accuracy script | A table of headings found, wrong and missed per paper; every gold quote found on its page |
| 6 | **Phase check:** run all 10 eval papers through the real pipeline; write down failures and timings; update README and DECISIONS | You click through, then decide whether Phase 2 is done |

## Tests

- **Queue and worker:** two workers never get the same job; 3-try limit; a job comes back after its timeout; reading a generated PDF, a scan with no text, a password-protected PDF; reconnect after the database drops.
- **Downloads:** with fake servers (`httpx.MockTransport`): a real PDF, a web page pretending to be a PDF, over 20 MB, a timeout, the rate limit, the arXiv → repository → publisher order.
- **Headings:** generated PDFs with numbered, unnumbered and fake headings (such as a bold sentence inside a paragraph), plus the 10-paper measurement.
- **API:** status fields; Retry only on your own papers; cleaning up `paper_texts`.

## Risks

- **Your Mac is the processing server.** Fine for you and a few testers; move to a paid server at 5 real users. The demo project is processed in advance.
- **Heading detection is a guess.** Some layouts (two columns, unusual fonts) will fool it. Empty when unsure, and measured, so we know how often.
- **Supabase Queues on the free plan:** checked on 2026-12-25: our Supabase project offers pgmq 1.5.1 (not yet turned on). Task 1 turns it on in a migration.
- **Open-access links change or block automatic downloads.** Those papers show "No free PDF found" with Upload; Phase 3's fingerprint check catches files that changed.
