# Phase 2 plan: reading PDFs in the background

**Status: waiting for approval. No code is written yet.** Earlier plans: [Phase 0](PLAN_PHASE0.md), [Phase 1](PLAN_PHASE1.md).

**Order:** Phase 1 Task 10 (deploy) comes first. Phase 2 code starts after the deploy works.

## Goal

At the end, every paper with a PDF is read automatically in the background. The Papers table shows each paper's progress live: **Queued → Finding PDF → Reading → Ready**, or **Failed** with the reason and a Retry button. Papers that are legally free online (arXiv, open-access links from OpenAlex) get their PDF without an upload.

"Read" means two things are stored for Phase 3:
- **the text of every page**, so a quote can later be checked against the exact page, and
- **the sections** (Abstract, Method, Results…), when GROBID can find them.

**Not in this phase:** the LLM and extracted fields (Phase 3), the PDF viewer with highlights (Phase 3), deployment of the worker to a server (no free option exists, see decision 2).

## Decisions for you

| # | Question | My recommendation | Why |
|---|---|---|---|
| 1 | How do background jobs wait in line? | **A table in our Postgres database, not Redis + arq.** This changes the tech stack in CLAUDE.md, so it needs your OK | The worker must keep asking "is there work?". Upstash's free Redis allows 500,000 commands a month, and arq asks about twice a second: over 5 million a month. Postgres has no such limit, is already there, and one less service is easier for one person to maintain. The status that the Papers table shows lives in the database anyway |
| 2 | Where does the worker run? | **On your Mac for now** | Render's free plan has no background workers and only 512 MB memory; GROBID needs about 3 GB. Hugging Face now asks for a paid plan to run Docker apps. Fly.io and Oracle need a card. Because the worker connects *out* to Supabase, it works with the live website too: papers are read whenever your Mac runs the worker, and wait as "Queued" otherwise. The website says so honestly. When there are real users, we revisit (a small paid server) |
| 3 | Do we keep a copy of open-access PDFs we download? | **No. Keep the text, the link and the file's fingerprint (sha256)** | Your 50 MB per user fits only about 20–40 PDFs, but the brief targets 20–100 papers. Free PDFs can be downloaded again from their source. Phase 3's viewer re-downloads the file and checks the fingerprint, so page numbers can't silently change. PDFs you upload are kept as now |
| 4 | When do we look for a free PDF? | **Automatically when a paper is added.** Papers added before Phase 2 get a "Find free PDF" action | The brief says "automatic fetch". It costs nothing: OpenAlex single lookups are free |
| 5 | What if GROBID isn't running? | **Read the pages anyway; mark sections as missing** | Your Mac has 8 GB, so GROBID can't always run. The brief says section is stored "if known". The table shows "Ready · no sections", and sections can be added later with Retry |

## Free limits that matter

Checked on 2026-12-25. If any of them asks for a card, stop and we choose something else.

| Service | Limit | What we do |
|---|---|---|
| Supabase database | 500 MB | Store page text only, about 50–100 KB per paper: thousands of papers fit. Word positions for highlighting are worked out from the PDF when needed (Phase 3), not stored |
| arXiv | Asks automated tools to go slowly (one request every 3 seconds) | One download at a time, 3 seconds apart, with a clear User-Agent |
| Publisher open-access links | Some lead to a web page, not a PDF | Check the file really is a PDF; otherwise "No free PDF could be downloaded — you can upload one" |
| GROBID on your Mac | ~3 GB memory, one paper at a time (tested in Phase 0) | The worker sends one paper at a time and retries if GROBID restarts |

## How the parts work together

```
Browser ──> Next.js ──> FastAPI ──> Postgres (papers + their status)
                                        ^
                                        │ "any work?" every 5 seconds
                                        │
                          Worker on your Mac ──> PyMuPDF (page text)
                                        │   └──> GROBID in Docker (sections)
                                        ├──> Supabase Storage (uploaded PDFs)
                                        └──> arXiv / open-access links (free PDFs)
```

- **The API never reads PDFs itself.** It only marks a paper "Queued". This keeps the API small enough for Render's 512 MB.
- **Claiming work safely:** the worker takes the next queued paper with `FOR UPDATE SKIP LOCKED`, a Postgres feature that stops two workers from taking the same paper. So a second worker can be added later without changes.
- **Stuck jobs:** if the worker crashes mid-paper, the paper is put back in line after 15 minutes. After 3 failed attempts it is marked Failed with the last reason.
- **Never twice:** text is stored by the file's fingerprint. The same PDF in two projects (or two users) is read once.
- **Is the worker on?** The worker writes "I'm alive" every 30 seconds. If it hasn't for 2 minutes, the Papers table says "Processing is paused: the processing computer is offline. Your papers will be read when it's back."

## Database changes

| Table | Change |
|---|---|
| `papers` | + `status` (`none`, `queued`, `fetching`, `reading`, `ready`, `failed`), `status_reason`, `attempts`, `claimed_at`, `status_changed_at`, `oa_pdf_url` (OpenAlex's free PDF link, saved when the paper is added) |
| `paper_files` | `storage_path` may be empty for downloaded free PDFs; + `source_url`; + `origin` (`upload` or `open_access`). Every row still has `sha256` |
| new `paper_texts` | `sha256` (key), `page_count`, `pages` (text of each page), `sections` (name, page and position of each heading), `parser_version`, `has_sections`, `created_at` |
| new `worker_heartbeat` | `last_seen` |

- `paper_texts` rows are deleted when no paper uses that fingerprint any more, like stored files are now.
- Phase 3 will add `extracting` to `status`.

## API changes

| Endpoint | Change |
|---|---|
| `GET /projects/{id}/papers` | Each paper now has `status`, `status_reason`, `page_count`, `has_sections` |
| `POST /papers/{id}/process` | **New.** Retry, or "Find free PDF" for older papers: puts the paper back in line |
| `GET /processing` | **New.** Is the worker online, and how many of my papers are waiting? |
| Adding a paper, uploading or replacing a PDF | Now also queue the paper. Removing a PDF clears its text if nothing else uses it |

## Screen: Papers tab (changed)

Approving this plan approves this layout.

```
┌─────────────────────────────────────────────────────────────────────────┐
│ ⚠ Processing is paused: the processing computer is offline.            │  ← only when
│   Your papers will be read when it's back.                              │    worker is off
├─────────────────────────────────────────────────────────────────────────┤
│ [Filter by title or tag...]                 [Export BibTeX] [+ Add papers]│
├──────────────────────┬──────────┬──────┬────────┬─────┬──────────────────┬─┤
│ Title                │ Authors  │ Year │ Tags   │ PDF │ Status           │⋮│
├──────────────────────┼──────────┼──────┼────────┼─────┼──────────────────┼─┤
│ Deep Residual Learn… │ He, Zha… │ 2016 │ cnn    │Open │ ● Ready · 12 pages│⋮│
│ Attention Is All Yo… │ Vaswani… │ 2017 │        │Open │ ◌ Reading…       │⋮│
│ BERT: Pre-training…  │ Devlin…  │ 2019 │        │  –  │ ◌ Finding PDF…   │⋮│
│ Some Paywalled Paper │ Smith…   │ 2021 │        │ Add │ No free PDF found│⋮│
│                      │          │      │        │     │ [Upload one]     │ │
│ Broken Scan          │ Lee…     │ 2019 │        │Open │ ✕ Failed: no text│⋮│
│                      │          │      │        │     │   (scan) [Retry] │ │
└──────────────────────┴──────────┴──────┴────────┴─────┴──────────────────┴─┘
```

- **Status badge** uses shadcn `Badge`; the reason is plain text under it, never hidden in a tooltip.
- **Live updates:** while any paper is Queued, Finding PDF or Reading, the page re-checks every 5 seconds and stops when all are done. No WebSockets: simple and enough.
- **"Ready · no sections"** is muted, so it doesn't look as complete as a paper with sections.
- **⋮ menu** gains "Read again" (and "Find free PDF" for older papers).
- Loading, empty and error states stay as they are.

## Tasks, in order

Ordered so the ones needing little internet come first. Each ends in something you can run and check.

| # | Task | What you can check |
|---|---|---|
| 1 | **Database and API:** the changes above; adding or uploading marks a paper Queued; Retry endpoint | API tests; a new upload shows "Queued" |
| 2 | **Worker, part 1:** the job line in Postgres, heartbeat, retries, stuck-job recovery; read uploaded PDFs with PyMuPDF and store the page text. Start it with one command | Upload a PDF, start the worker, the paper becomes Ready with its page count |
| 3 | **Papers tab:** status column, live updates, reasons, Retry and "Read again", the "processing is paused" banner | Watch a paper go Queued → Reading → Ready in the browser; stop the worker and see the banner |
| 4 | **Free PDFs:** save OpenAlex's free PDF link when adding; download from arXiv or the open-access link; check it's a PDF; keep only text, link and fingerprint | Add ResNet by arXiv ID with no upload; it becomes Ready on its own |
| 5 | **Sections with GROBID:** send the PDF to GROBID, read the headings and their pages, store them; skip cleanly when GROBID is off. Needs the GROBID image (~500 MB), probably still on your Mac from Phase 0 | A paper shows "Ready · 12 pages · 8 sections"; with GROBID off, "Ready · no sections" |
| 6 | **Phase check:** run everything on 10 real papers, write down failures and timings, update README and DECISIONS | You click through, then decide whether Phase 2 is done |

## Tests

- **Worker:** claiming (two workers never get the same paper), retries and the 3-attempt limit, stuck-job recovery, reading a generated PDF, a scan with no text, a password-protected PDF.
- **Downloads:** arXiv and open-access with fake servers (`httpx.MockTransport`): a real PDF, an HTML page pretending to be a PDF, a file over 20 MB, a timeout.
- **GROBID:** reading sections from a saved GROBID answer, so tests don't need GROBID running.
- **API:** status fields, Retry only on your own papers, cleaning up `paper_texts`.

## Risks

- **Your Mac is the processing server.** When it's off, nothing is read. This is fine for you and a few invited testers, not for public users. Revisit before Phase 6 (public demo).
- **GROBID memory:** with 8 GB, other heavy apps may need closing while GROBID runs.
- **Open-access links change.** If a free PDF later differs from the one we read (fingerprint changed), Phase 3 must re-read it rather than show wrong page numbers.
- **Publisher sites may block automatic downloads.** Those papers show "No free PDF found" with an upload button: honest, never faked.
