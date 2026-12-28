# Decisions log

Each entry says what was decided, why, and what would make us revisit it. Newest last.

## 2026-12-18: Claude is the first LLM provider

- **Decision:** use the Anthropic API for the Phase 0 extraction test, starting with `claude-opus-5-5`.
- **Why:** it supports output constrained to a JSON schema. All calls go through a thin `llm/` wrapper, so the provider can be swapped.
- **Revisit if:** the Phase 0 report shows weak accuracy or too high a cost per paper.

## 2026-12-18: Hosted Supabase project for development

- **Decision:** develop against a free hosted Supabase project. Use the Supabase CLI for migrations, not for a local database.
- **Why:** the development Mac has 8 GB of RAM, and GROBID alone may need about 4 GB. This narrows the "Local dev" row in CLAUDE.md section 4.
- **Trade-off:** development needs an internet connection.

## 2026-12-18: Human-made answer key for the extraction test

- **Decision:** the project owner picks and labels about 10 papers before seeing any LLM output. Three papers are for prompt tuning; the other seven are held back for the final test.
- **Why:** an answer key written by the LLM, or after reading its output, would be biased in its favour.

## 2026-12-18: Our code verifies quotes, not the LLM

- **Decision:** a quote counts as verified only if our code finds it in the parsed PDF text, after normalising spaces, line-break hyphens and ligatures.
- **Why:** LLMs can invent quotes. A found quote still does not prove that the extracted value is right, so the test scores the two separately.

## 2026-12-18: UI theme

- **Decision:** use shadcn/ui preset `b3ub6UfsP2` (indigo accent, zinc greys, IBM Plex Sans, Lucide icons), with Space Grotesk for headings only. It replaced preset `b27GcrRo` on the same day.
- **Colours:** components use theme tokens only; the values live in `apps/web/app/globals.css`. Amber is reserved for warning and unverified states.
- **Graph colours:** paper `#0072B2`, method `#E69F00`, model `#CC79A7`, dataset `#009E73`, metric `#F0E442`. Method is close to amber, so these colours are only for the graph and its legend, never for badges.
- **Changes to the preset:**
  - Headings stay in Space Grotesk. The preset uses Geist Mono, but CLAUDE.md keeps monospace for IDs and DOIs.
  - Darker red in light mode, because the original was too faint on its pale background (contrast 3.97; the accessibility minimum is 4.5).
  - A separate `--link` colour, because the dark-mode button indigo is too dark for text on a near-black page.
  - No single-key "d" theme shortcut, because it is easy to press by accident.
- **If another preset is applied:** it overwrites the first three changes, so check them again at `/dev/theme`.

## 2026-12-18: App shell

- **Project tabs are links, not shadcn Tabs.** Each tab has its own URL, so refresh, the back button and shared links keep the right tab open.
- **The project list lives at `/projects`.** `/` redirects there for now, which keeps it free for the landing page in Phase 6.
- **The sidebar hides below 1024px.** shadcn's default is 768px, which leaves too little room on tablets.
- **`/projects/preview` existed only in development.** It was removed in Phase 1, when real projects arrived.
- **shadcn files we edited:** `button.tsx`, `badge.tsx`, `sheet.tsx`, `sidebar.tsx` and `hooks/use-mobile.ts`. Adding components with `--overwrite` can undo these edits, so check `git diff` afterwards.

## 2026-12-18: Loading, empty and error states

- **Shared components:** every screen uses the ones in `apps/web/components/states/`. `/dev/states` shows them all during development.
- **Two error pages:** `app/(app)/error.tsx` keeps the sidebar when one page fails. `app/error.tsx` covers everything outside the app shell. "Not found" works the same way.
- **Known issue, fix in Phase 1:** the page for a project that doesn't exist is drawn in the browser, so dark-mode users may see a brief light flash. Recheck it when `projects/[projectId]/layout.tsx` loads real projects.

## 2026-12-18: The repository stays public

- **Decision:** the code stays in a public GitHub repository.
- **Why:** it is a portfolio project, and public source code fits PyMuPDF's AGPL licence.
- **What this means:** never commit keys, `.env` files or paper PDFs, because anyone can read the full history.

## 2026-12-18: GROBID runs locally, one paper at a time

- **Decision:** use the light `grobid/grobid:0.9.1-crf` image with a 3000 MB limit, started only when needed.
- **Tested on the 8 GB development Mac:** a 15-page paper took about 18 seconds on the first run and 2 to 4 seconds after that. A 75-page paper took about 27 seconds on the first run and 7 to 13 seconds after that.
- **Memory:** a 2560 MB limit crashed on the 15-page paper. At 3000 MB, the 75-page paper crashed on its second run until `MALLOC_ARENA_MAX=2` was set; then it ran five times in a row.
- **For Phase 2:** memory use stays close to the limit, so the worker must send one paper at a time and retry if GROBID restarts. Parallel requests are untested.
- **Figure positions aren't reliable:** after a restart, GROBID swapped the image positions of two figures in the same paper. The text and section names were identical. Use GROBID for sections only.
- **For hosting:** plan for a server with at least 4 GB of memory.

## 2026-12-18: How quotes are checked

- **Rule:** a quote is verified only if the same words appear in the PDF in the same order. Differences in spacing, hyphens inside words, ligatures and curly quotes are ignored, because they come from page layout. Spaces between digits still count, because "1 2" is not "12".
- **Quotes under 4 words are rejected**, because text such as "the model" is in every paper and proves nothing.
- **A wrong page is corrected** when the quote is found elsewhere in the PDF, and the item is marked `page_corrected`.
- **Unverified items are kept and marked**, never hidden.
- **Trial on two real papers:** using sentences that GROBID read from the same PDFs, 171 of 186 and 190 of 200 were verified. None of 722 altered sentences were accepted. Most misses were formulas, tables and sentences interrupted by a page number or table.
- **Limits:** "verified" doesn't prove that the value is right, and the section name given by the LLM isn't checked.

## 2026-12-18: PyMuPDF is pinned to 1.28.2

- **Why:** version 2 installs an AI layout package that doesn't declare its licence, plus large libraries we don't use. This matters more on a small server.
- **Revisit if:** 1.28.2 gets a security problem, or version 2 makes those packages optional.

## 2026-12-18: Test papers and answer key format

- **Papers:** six well-known papers and four from late 2026, in six layouts. The LLM has probably seen the well-known ones in training, so the report will show the two groups separately. The list and the tune/test split are in `eval/README.md`.
- **Split fixed in advance:** three papers are for tuning and seven for the final test, chosen before any LLM output exists.
- **TOML files:** Python reads them without an extra package, and quotes can be pasted over several lines without escaping quotation marks or backslashes.
- **Empty fields must be listed in `not_stated`**, so a forgotten field can't pass as "the paper doesn't say".
- **Answer keys are public, the PDFs are not.** The keys contain only short quotes.

## 2026-12-18: Smaller extraction test, with answer keys written by Claude

- **Decision:** the project owner chose a smaller test and asked Claude to write the answer keys. This replaces "Human-made answer key" and the ten-paper list above.
- **Scope:** five papers (two for tuning, three for the final test) and five fields: models, datasets, metrics, limitations and future work. The owner marks research problem, method and findings after the run, so we can't measure what the LLM misses there.
- **Main weakness:** Claude is also the model being tested. Scores against these keys show agreement, not accuracy, and shared mistakes are invisible. The report must say so next to every precision and recall figure.
- **What we did about it:** the keys were written from the full papers before any extraction was run, every quote was checked by code, and each file has `labelled_by = "claude"`.
- **Still independent:** the quote check, because our code searches the PDF itself.
- **Revisit if:** we publish an accuracy figure or rely on it for a product decision. A person should check or rewrite the test keys first.

## 2026-12-18: How the extraction test calls Claude

- **Setup:** `claude-opus-5-5`, effort `medium`, and at most 32,000 output tokens per paper, with answers constrained to our JSON schema. Only `apps/worker/.../llm/` imports the Anthropic SDK.
- **One request per paper, with the full text:** this is the simplest option and shows the model every page. Splitting papers into parts is only worth trying if results are weak.
- **No fallback model:** Anthropic can pass a refused request to another model. We leave this off, so the scores describe one model and refusals are visible. Reconsider it for real users in Phase 3.
- **Spending is opt-in:** `eval.run` only estimates the cost unless `--run` is given, and test papers also need `--split test`.
- **Results are saved by file, settings, prompt and schema.** Failed answers are saved too, because they also cost money.

## 2026-12-19: The extraction test runs on Gemini's free tier

- **Decision:** the project owner has no budget for API credit and approved Google Gemini instead of Claude. This replaces "Claude is the first LLM provider" and the setup in "How the extraction test calls Claude".
- **Setup:** `gemini-3.8-flash` (a stable model, free of charge on the free tier), thinking `medium`, at most 32,000 output tokens. The model is provisional until we see the account's rate limits, which Google doesn't publish.
- **Privacy:** Google uses free-tier data to improve its products. Only the five public papers may be sent. **PDFs from real users must not go through the free tier**, so Phase 3 needs a paid tier or another solution.
- **Effect on the scores:** Claude wrote the answer keys, so the tested model no longer grades itself. No person has checked the keys, so the scores show agreement between two models, not accuracy.
- **Code:** the runner only knows `LLMClient` and its errors. The Claude client stays, so switching back means changing one line in `eval/run.py`.
- **Private import:** the Google SDK keeps the errors of its newer API in a private module. Check it when updating `google-genai`.

## 2026-12-19: Extraction prompt version 3

Three versions were tried on the two tuning papers only. Each ran once per paper, so small differences may be chance.

| Prompt | Quotes verified | Limitations found (of 8 in the keys) | Problem |
|---|---|---|---|
| 1 | 61 of 64 | 4 | Missed half of the limitations |
| 2 | 87 of 90 | 7 | Listed about 10 models and datasets the authors only cite, with table titles as evidence |
| 3 | 74 of 76 | 7 | Kept |

- **Version 3 adds:** look for limitations in the whole paper, leave out models and datasets the authors didn't use, and choose quotes that name the item.
- **Limits of this comparison:** limitations were matched by Claude by reading, against keys that Claude also wrote. It is not an accuracy score.
- **Verified quotes are not enough:** version 2 had almost the same share of verified quotes but more wrong items. Precision must be measured too.
- **Still failing:** real sentences that are interrupted by a footnote or table in the PDF text. They stay unverified.

## 2026-12-22: Phase 1 choices

Approved by the project owner with the Phase 1 plan.

- **Sign-in with Google and GitHub only.** Supabase's built-in email sends only to the project team, at 2 emails an hour, so email sign-up would fail for real users.
- **Hosting on free plans:** the website on Vercel, the API on Render. Render sleeps after 15 minutes without requests, so the first request can take about a minute.
- **Licence: AGPL-3.0**, because PyMuPDF is AGPL unless a licence is bought. The licence file is added before the first deployment.
- **Invite-only until Phase 7.** The API refuses anyone whose email is not in `ALLOWED_EMAILS`. Account deletion, quotas and the privacy policy come first.
- **Supabase project:** `researchgraph-dev` in Tokyo (`ap-northeast-1`), the nearest region offered. The Data API is off, row level security is on for new tables, and the GitHub integration is not used.

## 2026-12-22: The API is the only way to the data

- **How:** the website sends the Supabase login token to our API. The API checks its signature with Supabase's public keys (ES256), the issuer, the audience `authenticated` and the expiry, then the invite list.
- **Why one door:** the rules about who can see what live in one place, in Python, where they are tested.
- **Second lock:** row level security is on for every table with no policies, and the browser roles have no rights. The public key cannot read anything even if the Data API is turned on.
- **Price of this choice:** the API connects as a database owner, so row level security does not protect us from a bug in the API. Every endpoint is tested with another user's project.
- **Tests use a plain Postgres in Docker** with a small stand-in for Supabase's `auth.users` table, so they are free, fast and offline.

## 2026-12-22: How sign-in works

- **Flow:** the browser goes to Google or GitHub through Supabase, comes back to `/auth/callback` with a one-time code, and the server exchanges it for a session kept in cookies (PKCE, which protects the code if someone intercepts it).
- **Invite check at sign-in:** the callback asks our API's `/me`. If the person isn't invited, they are signed out at once with a clear message. The API still refuses them later, so this check is only for a clear message.
- **Every page checks the session** in `proxy.ts` with `getClaims`, which verifies the token's signature. Signed-out visitors go to `/login`, and back to their page afterwards. Only paths on this site are accepted as "back to", so a link can't send people to another site.
- **Known side effect:** Supabase creates an account for anyone who signs in, before our invite check, so the email of an uninvited person is kept in Supabase Auth. Delete such accounts in the dashboard until Phase 7 adds a proper solution.
- **One `.env` for everything:** `next.config.ts` reads the root `.env`, and passes only the Supabase URL, the publishable key and the API address to the website.

## 2026-12-22: A missing project shows its message without notFound()

In Next.js 16, `notFound()` makes the server send an empty page, and the browser
then draws the 404 message. Before that happens the page is blank and the theme is
not applied yet, so dark mode shows a white flash. We tested this with `notFound()`
in a layout and in a plain page: the result was the same.

So the project layout draws the "Page not found" message itself, in the server HTML.
The page then returns status 200 instead of 404. That is acceptable because these
pages are private and only reachable when signed in, so no search engine sees them.
Addresses that match no page at all still use `app/not-found.tsx`, which is drawn on
the server and returns 404.

## 2026-12-23: How paper search uses OpenAlex

- **100 results per request, 25 per page on screen.** OpenAlex charges per request
  ($0.001 a search), not per result, so one paid request fills four pages.
- **Answers are saved for 7 days** (single papers for 30), in `openalex_cache`. Only our
  cleaned-up fields are saved, not OpenAlex's full answer, which is about ten times
  bigger: the free database has 500 MB. Rows older than 30 days are deleted.
- **The API key goes in a header**, never in the address, so it can't end up in logs or
  in the saved requests.
- **Errors:** "too many requests per second" is retried after the wait OpenAlex asks for.
  A used-up daily allowance, or OpenAlex being down, gives the user a plain message.
  Other refusals (such as a bad filter) are our mistake, so they are reported as errors
  instead of being hidden.
- **Known gap:** OpenAlex sometimes has two records for one paper (for example the arXiv
  version and the conference version of ResNet, with different DOIs). Our duplicate check
  compares OpenAlex ID, DOI and arXiv ID, so it may not catch such a pair. Phase 5's
  entity merging is the place to handle this, if it matters in practice.
- **Not yet:** a per-user search limit. All users share the key's $1 a day. That is fine
  while access is invite-only; Phase 7 adds per-user quotas.

## 2026-12-23: Adding papers by DOI or arXiv ID

- **One box for any ID.** The API reads DOIs, arXiv IDs (new and old style, with or
  without version) and OpenAlex IDs in the forms people paste: bare, with a prefix
  such as `arXiv:` or `doi:`, or as a link. Since 2015 arXiv IDs have five digits after
  the dot, so a four-digit one from 2015 on is refused as cut off.
- **Looked up in OpenAlex, one at a time.** Single lookups are free. Up to 20 IDs per
  paste, one after another, to stay under OpenAlex's requests-per-second limit.
- **The ID the user gave is kept.** For an arXiv ID, OpenAlex may return a record
  without one (another version of the paper). We then store the arXiv ID the user typed.
- **Papers OpenAlex doesn't know** get a plain "OpenAlex has no paper with ..." message.
  BibTeX import (Task 7) and PDF upload (Task 8) cover them.
- **Tags** are kept as typed, but the same tag in another case counts once ("NLP" and
  "nlp"). At most 20 tags of 40 characters per paper.

## 2026-12-23: BibTeX import and export

- **Library:** bibtexparser 2.1 (MIT), which uses pylatexenc to turn LaTeX such as
  `{\"u}` into plain text. Author names are split on " and " before that, so a braced
  name such as `{Google Research}` stays one name.
- **The file's own fields win.** OpenAlex only fills in what the file leaves empty (often
  the abstract and the OpenAlex ID). The user's reference manager is their source of truth.
- **One batch lookup per 100 IDs** (`filter=doi:a|b|...`), $0.0001 each, instead of one
  request per paper. If OpenAlex can't be reached, the file is still imported, and the
  summary says details come only from the file.
- **Duplicates:** by OpenAlex ID, DOI or arXiv ID as before; entries without any ID are
  compared by title (ignoring case, spaces and punctuation).
- **Broken entries** are listed by line number; the rest of the file is still imported.
  Repeated entry keys (common in Google Scholar exports) are kept as separate papers.
- **Export** escapes what LaTeX would change (`& % $ # _ { } ~ \` and `--`), so exporting and
  importing again gives back the same papers. This is tested. The non-standard `openalex`
  field keeps the link to OpenAlex; other tools ignore it.
- **Limits:** 1 MB and 500 entries per file. Next.js server actions accept 2 MB.
- **Not kept exactly:** the publication type is mapped to the nearest BibTeX entry type, so
  for example a "review" comes back as "article". `@string` macros joined with `#` are
  not resolved.

## 2026-12-23: 50 MB of PDFs per user

Each user may store 50 MB of PDFs in total, across all their projects; one file may be
at most 20 MB. Supabase's free plan has 1 GB of file storage for the whole app, so this
leaves room for about 20 users who fill their allowance (about 20–40 typical papers each),
instead of 10 at 100 MB. A per-project limit was rejected: one person could then fill
the whole 1 GB by making many projects. Only uploaded PDFs count; projects, papers, notes
and search use the database, which is separate.

## 2026-12-23: How PDFs are uploaded and stored

- **The browser sends the PDF straight to the API**, not through the website's server:
  Vercel's free plan refuses requests over 4.5 MB. The API allows this only from
  `WEB_ORIGIN` (CORS). It checks everything before storing: real PDF (by content, not
  name), opens without a password, at most 20 MB, fits in the user's 50 MB. The upload to
  storage directly from the browser was rejected: its checks would come after storing.
- **Storage:** a private Supabase bucket `papers`, reachable only with the secret key, which
  only the API has. The bucket itself also refuses files over 20 MB and non-PDFs.
- **Stored once per user:** files are named `<user id>/<sha256>.pdf`, so the same PDF in two
  projects is one file and counts once. A file is deleted when no paper uses it any more
  (removing a paper or its PDF, replacing a PDF, deleting a project).
- **Opening a PDF** goes through a private link that works for 5 minutes. Vercel also limits
  responses to 4.5 MB, so the file never passes through the website's server.
- **Which paper is it?** We look for an arXiv ID or DOI in the file name and on the first
  pages, and ask OpenAlex. OpenAlex's record is used only if its title appears in the PDF:
  a survey that cites ResNet's arXiv ID must not become "ResNet". Otherwise the paper is
  named after the PDF's own title or the file name, and the user is told.
- **Known gaps:** if the database change fails right after a file was stored, the file stays
  without a paper (rare; it only uses space). Deleting an account doesn't delete its files
  yet; Phase 7 adds account deletion and must do it.
- **PyMuPDF is AGPL.** The API now uses it too, like the worker; the repository's AGPL
  licence (Task 10) covers this.

## 2026-12-23 — Notes (Phase 1, Task 9)

- **Saved with a Save button, not on every keystroke.** Auto-saving would send a request
  per pause and needs conflict handling; one Save is simpler and clear. The page warns
  before you leave with unsaved changes.
- **Body kept exactly as typed** (plain text, up to 100,000 characters). No Markdown
  rendering yet, so no HTML can be injected; we can add rendering later without changing
  the data.
- **Tags work like paper tags** (same rules: up to 20, 40 characters each, repeats
  dropped ignoring case). The filter ignores case, so "Method" and "method" match.
- **Changing a note marks the project as changed**, so the dashboard shows the most
  recently used project first.

## 2026-12-25 — Licence: AGPL-3.0, with PyMuPDF

- **Decision:** keep PyMuPDF and license the whole project under AGPL-3.0. The official text
  is in `LICENSE`; the README explains it. This closes the open licence question.
- **Considered:** pdfplumber (MIT), which would allow any licence. Not chosen: PyMuPDF already
  works and is tested in the API and worker, is faster, and uses less memory (Render: 512 MB).
  The repository is public anyway, which is what AGPL asks for.
- **Rule:** every new dependency must be compatible with AGPL-3.0.

## 2026-12-25 — Phase 2: jobs wait in Postgres (pgmq), not Redis + arq

- **Decision:** use pgmq, the Postgres extension behind Supabase Queues. Changes CLAUDE.md §4.
- **Why not Redis:** the worker must keep asking for work. Upstash's free Redis allows
  500,000 commands a month; arq asks about twice a second (over 5 million a month).
- **Why pgmq over procrastinate or a hand-built table:**
  - It has what we need built in: claiming with `FOR UPDATE SKIP LOCKED`, a *visibility
    timeout* (a job that isn't finished in time becomes visible again), and a read counter.
  - **Stuck jobs recover by themselves:** if the Mac sleeps or the worker stops mid-job, the
    visibility timeout runs out and the job is taken again. No extra "stalled job" task, which
    procrastinate needs.
  - **Retry limit:** pgmq has none of its own. The worker checks the read counter: after 3
    tries the paper is marked Failed with the last reason and the job is archived.
  - **Same transaction:** adding a job is plain SQL, so marking a paper "Queued" and adding
    its job happen together or not at all. With Redis, one could happen without the other.
  - It is SQL only, with no Python framework, own schema migrations or LISTEN/NOTIFY
    (which Supabase's transaction pooler does not support). procrastinate is a good library,
    but brings more parts than one worker needs. A hand-built table would re-create what
    pgmq already does.
- **Polling:** the worker asks every 5 seconds when idle (within the 5–10 s you asked for).
- **Tests:** pgmq can be installed as plain SQL, so the test database needs no extension build.

## 2026-12-25 — Phase 2: the worker runs on the developer's Mac, no GROBID, no Docker

- **Worker on the Mac:** no free host without a card can run it (Render: no free workers;
  Hugging Face: Docker apps now need a paid plan; Fly.io and Oracle need a card). The worker
  connects out to Supabase, so it serves the live website too. When the Mac is off, papers wait
  as "Queued" and the website says processing is paused.
- **Move to a paid server when there are 5 real users** (people other than the developer and
  testers who use it for their own reviews).
- **The demo project (Phase 6) is processed in advance**, so visitors never see "Queued".
- **No GROBID:** it needs about 3 GB of memory; the Mac has 8 GB. Sections come from heading
  detection with PyMuPDF (text size, boldness, numbering, common names). **When unsure, no
  section is stored:** empty is better than wrong. Accuracy is measured on the 10 eval papers
  in Phase 2. No one-off comparison with GROBID.
- **No Docker:** without Redis and GROBID it is only needed for the test database, which moves
  to a local Postgres (much lighter on 8 GB).
  **Update 2026-12-26:** Homebrew has no ready-made Postgres for macOS 14 and would compile it
  for 1–2 hours, so the tests use the PostgreSQL 17.6 already installed on the Mac
  (EnterpriseDB installer) with pgmq 1.5.1 added. Same major version as Supabase (17.12).

## 2026-12-25 — Phase 2: free PDFs are read, not stored; the viewer fetches them on demand

- **Free (open-access) PDFs aren't stored**, to keep within 1 GB of storage. We keep the text,
  the link, the file's fingerprint (sha256), page sizes, and the position of every line.
- **The evidence viewer (Phase 3) still works:** our backend downloads the PDF when it is
  opened and checks the fingerprint. If the file changed or is gone, the viewer shows the
  stored text and the quote with a clear message, never a page that might be wrong.
- **Highlights:** page numbers and line positions are stored in Phase 2, so a quote can be
  highlighted even though the PDF isn't kept.
- **Which PDFs we fetch:** only legal open-access copies, in this order: arXiv, then
  repositories that OpenAlex lists (such as PubMed Central or university repositories), then
  open-access publisher copies. Rate-limited: arXiv one request every 3 seconds, other sites
  one per second.

## 2026-12-26 — Deploy Phase 1 now, then Phase 2

- An entry on 2026-12-25 moved the deploy to after Phase 2; that was a misunderstanding and is
  reversed. The deploy comes first, as planned.
- **How:** API on Render from `render.yaml` (free plan, Singapore, closest to the Supabase
  database in Tokyo); website on Vercel with only the three public settings. Steps in
  [DEPLOY.md](DEPLOY.md).
- **Checked before deploying:** Render's exact build and start commands on a clean copy (the API
  uses about 190 MB of its 512 MB), and a website build from a clean copy with no `.env`.

## 2026-12-26 — Phase 1 is online; lessons from the deploy

- **Live:** website on Vercel, API on Render (free plans), invite-only. Checked by the developer
  on the live site: sign-in, projects, search, adding by arXiv ID, PDF upload and opening, notes.
- **Waking the free API:** while Render starts a sleeping service (about 20–60 s), it answers
  502 at once instead of waiting. The website now waits for `/health` for up to 50 seconds and
  then sends the request once more. This is safe because the first request never reached the
  API. The login page also starts waking the API while the person picks an account.
- **Sign-in uses the new token directly:** right after exchanging the code, the new session cookie
  wasn't reliably readable in the same request. The callback now passes the token it just got,
  and logs (without the token) why the API check failed.
- **Lesson:** `API_URL` was first set to `localhost` on Vercel. The value is built into the code,
  so a change needs a redeploy. Our earlier tests used a ready-made session cookie and skipped
  the real sign-in callback; real OAuth must be part of the deploy check.

## 2026-12-27 — Phase 2: how the worker retries and stores lines

- **Two kinds of failure.** A problem with the file itself (no text, a password, not a PDF, a
  fingerprint that doesn't match) fails the paper at once with the reason: trying again would
  give the same answer. Anything else (storage down, a bug) is tried again after 1, then 2,
  then 3 minutes; after 3 tries the paper fails with the last reason. Bugs are logged in full.
- **A job lost to a sleeping Mac** comes back after 10 minutes by itself (pgmq's visibility
  timeout) and counts as one try.
- **A new PDF while the old one is being read:** the worker notices at the end and reads again.
- **Page text is built line by line, exactly as PyMuPDF's plain text** (checked on the 4 eval
  PDFs on disk), so each line's position points at the right characters of the stored text,
  and the quote checker sees the same text as before.
- **Lines are stored as short lists** `[page, x0, y0, x1, y1, start, end]` instead of named
  fields: about 35–60 KB per paper instead of roughly three times that.
- **Text is stored per file fingerprint and parser version**, so the same PDF is read once, and
  read again only after the reader changes.

## 2026-12-27 — Wait longer for the sleeping API

The projects page failed after the API had slept: Render held the request instead of answering
502, and waking took over 50 seconds, our old limit. The website now waits up to 100 seconds for
the API to wake (40 more for the request itself), and pages may run 150 seconds. Vercel's free
plan allows 300 seconds per request (checked 2026-12-27), so this costs nothing.

## 2026-12-27 — Phase 2: checking free PDFs before reading them

- **A free copy must be this paper:** at least 80% of the title's words must be on its first
  two pages. Not 100%, because titles with formulas or special characters are written
  differently in OpenAlex and in the PDF. Links to a web page, a different paper or a file over
  20 MB are skipped, and the next link is tried.
- **A site that is down** (503, 429, timeout) means "try again later", not "no free PDF".
- **"Find free PDF" for older papers** first asks OpenAlex for the paper's free links (a free,
  cached single lookup). If OpenAlex fails, the worker still tries arXiv.
- **Read again on a free copy** looks for it online again, because the copy may have changed.

## 2026-12-27 — Phase 2: finding section headings

- **Headings come from how they are printed**, not from the PDF's bookmarks: many papers have
  none (BERT's arXiv PDF has none), and using them where they exist would hide how well the
  detector really works. Rules: bold or bigger than the body text; or a number or a standard name
  ("References", "Abstract") set in capitals, another font or italics. Captions, table rows,
  running headers, the title block, formulas and long lines are dropped. Numbers give the level
  (`3` → 1, `3.2` → 2, Roman numerals with letters as sub-sections); without numbers, the biggest
  style is level 1. Only levels 1–2 are kept. Fewer than 3 headings means "no sections": empty is
  better than wrong.
- **Measured on 10 papers whose answer keys were written and checked before the detector
  existed:** precision 100% (every heading found is right), recall 98% (5 of 227 missed), levels
  100%. The 5 misses are ResNet appendix sub-headings printed exactly like bold paragraph starts;
  catching them would bring in false headings elsewhere.
- **Honest caveat:** the rules were improved after seeing failures on these same 10 papers, so
  this is no longer a blind test. One unseen paper (BERT, arXiv 1810.04805v2) was checked after:
  all 31 headings found, with none false (counting the appendix title as a heading); its first run split the appendix title over 3 false headings,
  fixed by joining wrapped bold lines that sit in separate blocks. Expect lower accuracy on
  unusual layouts; Task 6 runs the real pipeline again.
- **Stored with the page text** as `{name, level, page, y}`. The parser version went up to `/2`,
  so "Read again" re-reads older papers and adds their sections.

## 2026-12-27 — A dropped database connection doesn't fail papers

On a slow network, a free PDF took about 4.5 minutes to download; the worker's database
connection died meanwhile, so it couldn't save the result or reschedule the paper, which then
waited for the 10-minute safety timeout ("Finding PDF…" for 11 minutes). Now the worker
remembers the paper in hand and puts it back in the queue right after reconnecting.

The same day the worker's log showed the connection dropping every 1–3 minutes, even when
idle, so drops used up a paper's 3 tries within minutes. Now a drop doesn't count as a try:
the job is sent again as a new one, carrying a count of its drops; after 10 drops, a drop
counts as a try again, so nothing loops forever. The connection is also declared dead only
after about 3 minutes of silence (was 1), since on a slow network it often survives a stall.

## 2026-12-27 — Keep the free API awake; run the website's server in Singapore

- **Waking the sleeping API took 25–60 s** on almost every visit (Render's free plan sleeps
  after 15 minutes). A GitHub Actions job (`.github/workflows/keep-api-awake.yml`, free because
  the repository is public) visits `/health` every 10 minutes. The free plan's 750 hours a
  month cover one service running all month (about 744 hours), so this works only while the
  API is our only Render service. The address is a repository secret, `API_HEALTH_URL`.
  GitHub may start scheduled runs late, so an occasional slow first visit can still happen.
- **Vercel ran the website's server in Washington (`iad1`)**, while the API is in Singapore and
  the database in Tokyo: every page crossed the Pacific several times. `apps/web/vercel.json`
  moves it to Singapore (`sin1`); the free plan allows one region.

## 2026-12-27 — Phase 3: which papers the AI reads, table names, human check

- **Only public papers go to the free Gemini service** (arXiv ID, a legal free copy listed by
  OpenAlex, or a free-copy PDF), even when the user uploaded the file. Other papers wait for a
  private AI setup: the free tier may use what we send, and there is no budget for a paid one.
  Most ML papers are on arXiv, so this covers most of the target users' papers.
- **Names printed only in tables** get their own badge, "found on page (table)", after our code
  finds the name on the page the AI gave. They are never shown as fully verified (Phase 0:
  35 of 40 failed quotes were such names).
- **A person judges extraction on 2 papers from their own field** before any prompt tuning, so
  that quality is measured by a person, not by agreement between two AI models.

## 2026-12-28 — Phase 3: limits of the free AI tier; one quote checker for API and worker

- **The free Gemini tier allows about 20 requests a day for gemini-3.8-flash**, per Google
  Cloud project, so shared by all users. Confirmed on 2026-12-28 by Google's own 429 answer:
  quota `GenerateRequestsPerDayPerProjectPerModel-FreeTier`, value 20, resetting at midnight
  Pacific time. Not yet known: whether requests that fail with 503 ("busy") count towards it.
  If they do, retrying a busy service often can use up the day. So there are two limits, both settings in `.env`:
  `AI_CALLS_PER_DAY` (default 20, the whole site; papers past it wait until the reset at
  midnight Pacific time) and `EXTRACTIONS_PER_MONTH` (default 20 per user). With more than a
  handful of users, 20 a day is the real limit: a paid tier or another model will be needed.
- **The free tier may use what we send** to improve Google's products, so only public papers
  are sent (decision of 2026-12-27).
- **The quote checker moved to `packages/schema`**, so the API checks a quote a user types
  exactly as the worker checks the AI's. It is plain text matching with no new libraries.
- **Corrections survive re-processing** through `extracted_items.ai_value`: what the AI first
  said is kept when the user edits or removes an item, and a new AI answer with the same value
  is not added again.

## 2026-12-28 — Phase 3: how the worker runs extraction

- **Gemini through `generateContent`, not the Interactions API.** On 2026-12-27, while the
  model was overloaded, an Interactions call hung for 10 minutes even for "2+2", while
  `generateContent` answered "503" in 3 seconds. The client now has a 5-minute timeout and
  no automatic retries: the worker decides when to try again.
- **Extraction is a step of the same job, after reading.** One job reads the PDF, then asks
  the AI, then marks the paper Ready. A paper is Ready even when extraction was not done; the
  separate `extraction` column says why (private, over the monthly limit, PDF may be wrong,
  waiting, failed).
- **Waiting for the AI service doesn't use up a try.** When the service is busy (15 minutes)
  or its daily limit is used up (until midnight Pacific), the job is sent again with a delay
  as a new job, like a lost connection. After 12 waits extraction is given up.
- **A failed AI answer counts towards the daily limit, a busy service doesn't**: a busy
  service gave no answer and used no tokens.
- **The cache is shared by all users** (same file, prompt version, model and settings). A
  copy from the cache doesn't count towards a user's monthly limit.
- **Evidence is decided by our code**: `verified` when the quote is found (with its position
  for the highlight), `found_in_table` when a name is printed on the page the AI gave but the
  quote isn't found (the name itself becomes the quote), otherwise `unverified`.
- **AI items from an older PDF of the paper are removed** before a new extraction, since their
  pages point into another file. Items the user added, edited or removed are kept.

## 2026-12-28 — Phase 3: the paper page

- **react-pdf 11** (MIT; pdf.js inside is Apache-2.0) shows one page at a time, without
  its text and link layers: fewer moving parts, and the quote highlight is ours.
- **Highlights come from the API as boxes**, fractions of the page's width and height,
  computed from the line positions saved in Phase 2. Fractions stay right at any zoom.
  A quote that starts or ends inside a line gets that part of the line, estimated from its
  share of the characters, so the edges can be a little off.
- **Free copies pass through our API** (`GET /papers/{id}/free-copy`) without being stored,
  because arXiv and others don't let browsers load their PDFs into another site. The API
  checks the file's fingerprint first: if the copy online changed, its pages may not match
  the highlights, so it says so instead of showing the wrong place. The database connection
  is not held during the download.
- **The page lives under the project** (`/projects/<id>/papers/<paperId>`), so the project's
  tabs stay on top with Papers selected.
- **"Found in the PDF only"** hides unverified items, and keeps names found on the page
  (usually in a table), which are on the page even without a full sentence.

## 2026-12-28 — The API connects through Supabase's transaction mode

- **Session mode (port 5432) allows 15 clients at once** on the free plan. Each API copy
  keeps up to 5 connections, so the live API, a Render deploy (old and new copy for a few
  minutes), the API on the Mac and the worker together used all 15, and the local API got
  "max clients reached".
- **The API now uses transaction mode (port 6543)** through `API_DATABASE_URL`: a connection
  is borrowed only while a request's transaction runs, so any number of API copies share a
  few real connections. This suits the API, which does one short transaction per request.
  Prepared statements are turned off, because each transaction may get another connection.
- **The worker stays on session mode** (`DATABASE_URL`): it keeps session settings (a
  statement time limit) and needs only one connection.

## Open questions

- **Private papers (after v1 or with a budget):** a paid AI tier that doesn't use the data, or users' own keys. Until then, only public papers are extracted.


## 2026-12-28: The graph is built from items when the Graph tab opens, and merges are aliases

- **Context:** Phase 5 needs one node per thing, and user merges must survive re-processing.
- **Decision:** Names are normalised (case, spaces, punctuation ignored) and identical keys
  merge automatically. Anything else is only *suggested* (abbreviation in brackets, initials,
  variant), never merged without the user. A merge stores the other spelling as an alias, so
  the same name read again later joins the same entity. Edges are rebuilt from the items each
  time the Graph tab opens (fast in Postgres), so corrections show at once. Methods stay on the
  paper's panel because they are sentences, not names.
- **Why:** No AI cost, predictable, and evidence-first: every edge points at an item with a
  quote and page; unverified edges are drawn dashed.
- **Graph library:** Cytoscape.js (MIT), as planned in CLAUDE.md, loaded only in the browser.

## 2026-12-28 — Supabase keeps the API awake; GitHub's job is the backup

- **GitHub ran the 10-minute keep-awake job only about 4 times a day** (it delays and drops
  scheduled runs on busy days), and three runs failed because they gave up after 4 s while
  the API was still waking (Render answers 502 meanwhile). The job now retries for about
  3 minutes and stays as a backup.
- **Supabase's scheduler (`pg_cron`) now visits `/health` every 10 minutes** through `pg_net`,
  set up once by `scripts/keep_awake.py` (not a migration: the local test database lacks
  these extensions). No new account or card. The live address is passed in when the script
  runs, so it stays out of the repository. A second job deletes the scheduler's run history
  after 7 days. `--remove` undoes it.
- Render's free-plan page says nothing for or against such visits; the 750 free hours a month
  still cover exactly one always-on service.
