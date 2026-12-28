# Phase 7 plan: Hardening

**Status (2026-12-28):** approved, with Task 0 (speed) added at your request. Coding starts only after
Phases 3–6 pass their checks (they need the AI, after its daily reset at 2 pm Dhaka).

## Goal

Make ResearchGraph safe to open to real users:

1. People can see their usage and delete their account and everything in it.
2. Limits protect the free services (AI, storage, OpenAlex) from one heavy user.
3. Errors are recorded where I can see them, not only in a terminal.
4. The database can be restored if something goes wrong.
5. A privacy policy says plainly what is stored and who processes it.
6. Sign-up opens to everyone, and the README and a technical write-up explain the project.

## What already exists (no work needed)

- Monthly AI limit per user (`EXTRACTIONS_PER_MONTH`, default 20) and the site's daily
  AI limit (`AI_CALLS_PER_DAY`), shared by the API and worker.
- Storage limit of 50 MB of PDFs per user, and a 20 MB limit per PDF.
- `GET /me/usage`, which returns papers extracted this month and storage used.
- Uploaded (private) PDFs are never sent to the AI; only public papers are.
- An email allowlist (`allowed_emails`) that keeps the API closed until accounts can be deleted.

## Decisions to approve

| Question | Proposal | Why |
|---|---|---|
| Delete account | Deletes projects, papers, notes, extraction results, graph, the user's files in Storage, then the Supabase sign-in itself. No "undo"; the user types `delete` to confirm | Users must be able to leave and take their data with them; a typed word prevents accidents |
| Extra limits | 20 projects per user, 200 papers per project, 100 OpenAlex searches per user per day. All set in `.env` | The OpenAlex key's daily budget is shared by everyone |
| Error tracking | **Option A (proposed):** an `error_log` table in Postgres, written by the API and worker, and a short script that lists the latest errors. **Option B:** Sentry's free plan (a new outside service; I'd check its terms and that it needs no card before you sign up) | Option A needs no new account, no card, and stays inside the stack rule of "no extra services" |
| Backups | A script, `scripts/backup.sh`, that runs `pg_dump` into a git-ignored `backups/` folder on your Mac, run weekly by you. I'll also test a restore into the local test database once | Supabase's free plan backups can't be relied on for restores; one tested restore proves the backup works |
| Uploaded PDFs | Not backed up (open-access ones can be fetched again; uploads are the user's own copies). Stated in the privacy policy | Copying all files weekly would fill your disk and network |
| Privacy policy | A public page at `/privacy`, in plain words. I write a draft; you read it before it goes live. It is not legal advice | Required before strangers sign up |
| Open sign-up | Remove the email allowlist **after** delete account and the privacy page are live | The allowlist exists only until those two are done |

## Screen 13: Settings (`/settings`)

```
+------------------------------------------------------------------------------+
| Settings                                                                      |
|                                                                               |
| Profile                                                                       |
|   Email          you@example.com   (from Google or GitHub, read-only)         |
|   Signed in with Google                                                       |
|                                                                               |
| Usage this month                                                              |
|   AI extraction   [██████░░░░░░]  12 of 20 papers   Resets on 1 January       |
|   Storage         [██░░░░░░░░░░]  41 MB of 50 MB                              |
|   Projects        3 of 20                                                     |
|                                                                               |
| Danger zone                                                                   |
|   Delete account                                                              |
|   Deletes all your projects, papers, notes and files. This can't be undone.   |
|   [ Delete account ]  → dialog: type "delete" to confirm → [Delete forever]   |
+------------------------------------------------------------------------------+
```

- Built from shadcn `Card`, `Progress`, `Button`, `AlertDialog`, `Input`.
- 4 states: loading (skeleton cards), error (message + retry), filled. "Empty" doesn't
  apply: a signed-in user always has a profile; zero usage shows as "0 of 20".
- After deletion: signed out and sent to `/` with a toast "Your account was deleted."

## Privacy page (`/privacy`)

A public text page with the same header and footer as `/tools`. Sections: what we store,
why, who processes it (Supabase, Vercel, Render, Google Gemini for public papers only,
OpenAlex for search), how long, how to delete it, contact. Linked from the footer and the
sign-up page.

## Tasks, in order

Each ends in something you can try; each is its own branch.

0. **Speed and reliability** (added 2026-12-28 after you asked for a smoother system).
   - Keep the live API awake: done the same day (Supabase scheduler, GitHub job as backup;
     see DECISIONS.md).
   - Rebuild the graph only when papers or extracted fields changed since the last build,
     not on every visit to the Graph tab.
   - Time every live page (server timing in the API's log); any page over 1 s on a warm
     API gets fixed (fewer round trips to the database, calls made in parallel).

1. **Extra limits (API).** Projects per user, papers per project, OpenAlex searches per
   day. Clear 429/403 messages shown in the UI. pytest for each limit.
2. **Delete account (API).** `DELETE /me`: removes Storage files, then the user's rows
   (in one transaction), then the Supabase user via the admin API. pytest with a test
   user, including "files shared with another user's paper are kept".
3. **Settings screen (web).** Profile, usage, delete account, as wireframed above.
4. **Error log.** Migration for `error_log`; the API's error handler and the worker write
   to it (message, route or job, time, no personal data, no PDF text). Script
   `uv run python -m scripts.errors` lists the latest 20. Old rows deleted after 30 days.
5. **Backups.** `scripts/backup.sh` + one tested restore into the local test database.
   Steps written in `docs/BACKUPS.md`.
6. **Privacy page.** Draft for your review, then the page, footer link and sign-up link.
7. **Open sign-up.** Remove the allowlist (code and `.env.example`), after Tasks 2, 3
   and 6 are live. Record the decision in `docs/DECISIONS.md`.
8. **README and technical write-up.** README: what it is, screenshots, live link, demo
   link, how to run it. `docs/TECHNICAL.md`: architecture, the evidence check, the queue,
   entity merging, limits, and what I'd do differently. For the portfolio.
9. **Phase check.** Full test suites, `pnpm build`, and a click-through on the live site:
   sign up with a fresh account, use it, see usage, delete it, confirm everything is gone.

## Database changes

- `error_log (id, at, source, route_or_job, message, detail)`; no user email, no paper text.
- No other new tables: limits read counts from existing tables.

## API endpoints

| Method | Path | What |
|---|---|---|
| `GET` | `/me/usage` | Exists; gains `projects` and `projects_limit` |
| `DELETE` | `/me` | Deletes the account and everything in it |

## Not in this phase

Paid hosting for the worker (only after 5 real users), v2 features, email notifications,
data export of a whole account (BibTeX export per project already exists).
