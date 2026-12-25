# Phase 1 plan: accounts, projects and papers

**Status: approved; Tasks 1–9 done and checked locally. Task 10 (deploy) moved to right after Phase 2.** The finished Phase 0 plan is in [PLAN_PHASE0.md](PLAN_PHASE0.md).

## Goal

At the end, someone can sign in, create a project, find papers, add them in four ways (search, DOI/arXiv ID, BibTeX, PDF), write notes, and export the project as BibTeX, on a public web address.

**Not in this phase:** reading PDFs, downloading open-access PDFs automatically (both Phase 2), the LLM, comparison, graph, settings and account deletion (Phase 7).

## Decisions for you

| # | Question | My recommendation | Why |
|---|---|---|---|
| 1 | How do people sign in? | **Google and GitHub buttons**, no passwords | Supabase's built-in email only sends to our own team (2 emails an hour), so sign-up and password reset by email would fail for real users. Email login can come later with a separate email service |
| 2 | Where does the API run? | **Render's free plan**; the website on Vercel's free plan | Both are in the brief. Render sleeps after 15 minutes without use, and the next visit waits about a minute. We show a "waking up" message |
| 3 | Which licence? | **AGPL-3.0** | PyMuPDF requires it unless we buy a licence. Others may use the code, but must also share their changes |
| 4 | Who can use it before Phase 7? | **You and people you invite** | Account deletion, quotas and the privacy policy come in Phase 7. A list of allowed email addresses is enforced by the API |

## Free limits that matter

Checked on 2026-12-19 in each provider's documentation. If any of them asks for a card, stop and we choose something else.

| Service | Free limit | What we do |
|---|---|---|
| Supabase | 500 MB database, 1 GB files, 50 MB per file | At most 20 MB per PDF and 50 MB per user, across all their projects (changed from 100 MB on 2026-12-23) |
| Supabase | Pauses after 1 week without use | Restart it in the dashboard |
| OpenAlex | $1 of free use a day: about 1,000 searches. Single lookups are free | Save every answer, so the same search isn't paid for twice |
| Render | 512 MB memory, sleeps when idle | Enough for this API |

**Problem to solve before Phase 2:** Render has no free background workers, and GROBID needs about 3 GB of memory. We have no free hosting for PDF processing yet. The simplest option is to run it on your Mac at first.

## How the parts work together

```
Browser --- sign in ---------> Supabase Auth
   |                              |
   | request + login token        | public keys
   v                              v
Next.js (Vercel) ----------> FastAPI (Render) ---> Postgres + private files (Supabase)
                                  |
                                  +--------------> OpenAlex
```

- **The API is the only way to the data.** It checks the login token and that the project belongs to this user. This keeps the rules in one place.
- **Second lock:** row level security is on for every table without any policy, so the public Supabase key can't read anything.
- **PDFs are private.** The API gives the owner a link that expires after a few minutes.

## Database

| Table | Columns |
|---|---|
| `projects` | id, owner_id, name, description, created_at, updated_at |
| `papers` | id, project_id, openalex_id, doi, arxiv_id, title, authors, year, venue, type, abstract, tags, source, created_at |
| `paper_files` | id, paper_id, storage_path, sha256, size_bytes, created_at |
| `notes` | id, project_id, title, body, tags, created_at, updated_at |
| `openalex_cache` | request, response, fetched_at |

- The same paper can't be added twice to one project (by OpenAlex ID, DOI or arXiv ID).
- Papers belong to one project instead of being shared. It repeats some data, but one user can never see or change another's.
- `sha256` is the file's fingerprint. Phase 3 uses it to avoid processing the same PDF twice.

## API

| Endpoint | Purpose |
|---|---|
| `GET /health` | Is the API awake? |
| `GET, POST /projects` and `GET, PATCH, DELETE /projects/{id}` | Manage projects |
| `GET /search` | OpenAlex search: words, years, type, page |
| `GET, POST /projects/{id}/papers` | List papers; add one by OpenAlex ID, DOI or arXiv ID |
| `PATCH, DELETE /papers/{id}` | Change tags, remove a paper |
| `POST /projects/{id}/papers/bibtex` and `GET /projects/{id}/bibtex` | Import and export |
| `POST /projects/{id}/papers/pdf` | Add a paper from a PDF |
| `POST, GET /papers/{id}/file` | Attach a PDF; get a temporary link |
| `GET, POST /projects/{id}/notes` and `PATCH, DELETE /notes/{id}` | Notes |

## Wireframes

Every screen also has loading, empty and error states, built from the Phase 0 components. Approving this plan approves these layouts.

**Sign in** (`/login`)
```
+------------------------------------------+
|              ResearchGraph               |
|   Compare papers with linked evidence    |
|       [ Continue with Google ]           |
|       [ Continue with GitHub ]           |
+------------------------------------------+
```

**Dashboard** (`/projects`)
```
| Projects                  [+ New project] |
| +---------------+  +---------------+      |
| | Name      [⋮] |  | Name      [⋮] |      |
| | Description   |  | Description   |      |
| | 12 papers     |  | 3 papers      |      |
| +---------------+  +---------------+      |
  [⋮] = rename, delete (asks to confirm)
  New project: dialog with name and description
```

**Papers tab**
```
| Project name                                          |
| [ Papers ] [ Compare ] [ Graph ] [ Notes ]            |
| [Filter by title or tag]  [Export BibTeX] [+ Add papers] |
| Title             | Authors     | Year | Tags | PDF   |
| Paper title  [⋮]  | A. Name +3  | 2024 | nlp  | Open  |
| Paper title  [⋮]  | B. Name     | 2021 |      | Add   |
  Add papers: dialog with tabs  Search | DOI / arXiv | BibTeX | PDF
  After a BibTeX import: "18 added, 2 already here, 1 could not be read"
```

**Search** (`/search`, opened from the top bar)
```
| [ words ...................... ] [Search]        |
| Years [from]-[to]   Type [any v]                 |
| 1,240 results                                    |
| Title                          [Add to project v]|
| Authors · 2023 · venue · DOI                     |
| First lines of the abstract...                   |
| [Previous]  [Next]            Data from OpenAlex |
```

**Notes tab**
```
| [+ New note]      |  Title                       |
| Note title        |  Tags                        |
| Note title        |  Text area                   |
| Filter by tag     |  [Save]  [Delete]            |
```

## Tasks, in order

I stop after each one so you can check it. **You** = only you can do it.

1. **Accounts (You):** run `supabase login`, create the `researchgraph-dev` project if it doesn't exist, put its keys in `.env`, and get a free OpenAlex key. I give you the steps.
2. **API and database:** `apps/api`, the tables, a test database in Docker, login token check, `GET /health`.
   *Check:* tests pass, and a request without a token is refused.
3. **Sign in:** login page, user menu with sign out, protected pages. **You** create the Google and GitHub login apps with my steps.
   *Check:* sign in and out; `/projects` sends you to the login page when signed out.
4. **Projects:** dashboard, sidebar list, create, rename, delete, and the dark-mode flash on a missing project's page (moved from Task 3, because it needs real projects).
   *Check:* a second account can't open your project, even with its address.
5. **Search:** OpenAlex connection with saved answers, search page, add to project.
   *Check:* search, add a paper, see it in the Papers tab; adding it again is refused politely.
6. **Papers tab, DOI and arXiv:** table, tags, remove, add by ID.
   *Check:* add `1512.03385` and see ResNet.
7. **BibTeX:** import with a summary, export.
   *Check:* export a project and import the file into an empty one; nothing is lost.
8. **PDF upload:** private storage, size and type checks, open the file.
   *Check:* a non-PDF and a file over 20 MB are refused with a clear message.
9. **Notes and tags.**
   *Check:* write, edit, filter and delete a note.
10. **Put it online:** licence file, Vercel, Render, the invite list. **You** create both accounts with my steps.
    *Check:* do everything above on the public address, with a second person.

## Tests

- Every endpoint is tested for "not signed in" and "someone else's project".
- OpenAlex is replaced by saved answers in tests, so tests are free and work offline.
- Web: lint, type check and build after each task, plus the clicks listed above.

## Risks

- **Papers missing from OpenAlex:** the user can still add them by BibTeX or PDF.
- **Files larger than the limits:** refused with an explanation. 1 GB is enough for about 20 full accounts at 50 MB each, so inviting many users needs another solution.
- **Hidden costs:** no card is entered anywhere in this phase.
