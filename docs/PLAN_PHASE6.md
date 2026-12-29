# Phase 6 plan: Tools directory, landing page, demo project

**Status (2026-12-28):** approved. Tasks 1–5 built (30 tools, see the note under Tasks). Task 6 (demo content) needs an AI day. Started before Phases 3–5 are
checked, by your choice: those checks need the AI and happen after its daily reset (2 pm Dhaka).

## Goal

1. **Tools Directory:** about 40 research tools, filterable, each with a detail page,
   an official link and the date the facts were last checked.
2. **Landing page** at `/`: explains ResearchGraph, links to the demo, sign up.
3. **Demo project:** a real project anyone can open without an account, read-only.

## Decisions to approve

| Question | Proposal | Why |
|---|---|---|
| Where tool data lives | One reviewed file in the repo (`apps/web/lib/tools.ts`), no database | It changes a few times a year; a file is free, versioned and reviewable |
| How facts are checked | I read each tool's official site (pricing, features) and record the date; anything I can't confirm is left out, not guessed | §2: empty is better than wrong |
| Who sees the directory | Public, no account needed | Useful on its own, and good for the portfolio |
| Demo papers | 5–8 ML papers on arXiv under **CC BY 4.0**, so their PDFs may be shown and shared | Copyright: other licences don't allow redistribution |
| Demo fields | Extracted by the normal pipeline (uses ~8 of the 20 free AI calls of one day), then checked by you | Never invent data to fill the demo |
| How the demo is public | A `demo` flag on one project; new API routes `/demo/...` that need no sign-in and only read | The normal routes stay owner-only; no write path is opened |

## Screen 11: Tools Directory (`/tools`)

```
+------------------------------------------------------------------------------+
| Tools Directory                                                               |
| Tools for finding, reading, organising and writing research. Checked by hand. |
| [ Search tools...        ]   [x] Free plan  [x] AI-powered                    |
| Categories: (All) (Search) (Reference managers) (Reading) (Literature maps)   |
|             (AI assistants) (Writing) (Data & code)                           |
|------------------------------------------------------------------------------|
| +----------------------+ +----------------------+ +----------------------+   |
| | Zotero         Free  | | Connected Papers     | | Elicit       AI      |   |
| | Reference manager    | | Literature map       | | AI assistant         |   |
| | Collects and cites…  | | Graph of related…    | | Finds papers and…    |   |
| | Free · Open source   | | Free plan · Paid     | | Free plan · Paid     |   |
| +----------------------+ +----------------------+ +----------------------+   |
|  ... 3 columns on a laptop, 2 on a tablet                                     |
| "12 tools match" · empty: "No tool matches. [Clear filters]"                  |
+------------------------------------------------------------------------------+
```

## Screen 12: Tool detail (`/tools/[slug]`)

```
+------------------------------------------------------------------------------+
| ← All tools                                                                   |
| Zotero                                   [ Visit official site ↗ ]            |
| Reference manager · Free · Open source                                        |
| Last checked: 28 Dec 2026                                                     |
|------------------------------------------------------------------------------|
| What it's for        One paragraph                                            |
| Features             • bullet list                                            |
| Pricing              Free plan / paid plans, in plain words, as on the site   |
| Alternatives         [Mendeley] [EndNote] [JabRef]  (cards link to them)      |
| Facts change: check the official site before you rely on prices.              |
+------------------------------------------------------------------------------+
```

## Screen 1: Landing page (`/`)

```
+------------------------------------------------------------------------------+
| ResearchGraph                              [Tools] [Log in] [Sign up]         |
|------------------------------------------------------------------------------|
|   Compare research papers with the evidence one click away.                   |
|   Upload or find papers; ResearchGraph extracts methods, datasets and         |
|   findings, links each one to the sentence it came from, and builds a graph.  |
|        [ Open the demo project ]   [ Sign up free ]                           |
|   (screenshot of the real demo: compare table or graph)                       |
|------------------------------------------------------------------------------|
|  1 Add papers        2 Every value has a source      3 Compare and connect    |
|  OpenAlex, DOI,      page + quote, highlighted;      table, CSV/Markdown,     |
|  arXiv, BibTeX, PDF  unverified values marked        graph of shared names    |
|------------------------------------------------------------------------------|
|  What it is not: it doesn't decide research gaps for you. You verify.         |
|  Footer: GitHub (AGPL-3.0) · Privacy (Phase 7) · Tools Directory              |
+------------------------------------------------------------------------------+
```

- Signed-in visitors see it too, with "Open your projects" instead of Sign up.
- The screenshot is of the real demo, taken once the demo is ready (no mock-ups).

## Demo project (`/demo`, read-only)

```
+------------------------------------------------------------------------------+
| (i) Demo project: read-only. Sign up to make your own.   [Sign up]            |
| <Demo title>    [ Papers ] [ Compare ] [ Graph ]                              |
| ... the same screens as a real project, with no add, edit, merge or upload    |
+------------------------------------------------------------------------------+
```

- Paper pages work too: PDF on the left (the arXiv copy), fields and quotes on the right.
- The 4 states as everywhere; "Notes" is left out of the demo.

## Tasks

| # | Task | What you can check |
|---|---|---|
| 1 | **Tool data**: categories, ~40 tools checked on their official sites, with dates | Read the list; spot-check 3 tools against their sites |
| 2 | **Tools Directory + detail pages** (public), filters, search, 4 states | Filter "Free + AI"; open a tool; its link goes to the official site |
| 3 | **Landing page** | `/` while signed out and signed in; both themes; tablet width |
| 4 | **Demo, backend**: `demo` flag (migration), read-only `/demo` API routes, tests that nothing can be written | Tests pass |
| 5 | **Demo, frontend**: Papers, Compare, Graph and paper pages, read-only | Open `/demo` in a private window |
| 6 | **Demo content**: choose CC BY papers with you, process them after an AI reset, you check the fields | The demo looks right to you |
| 7 | **Phase check** on the live site | You decide whether Phase 6 is done |

**Task 1 result:** 30 tools, not ~40. 44 were tried; 14 sites blocked the page reader or
showed no text (dblp, CORE, BASE, Lens, Unpaywall, Connected Papers, Inciteful, SciSpace,
Perplexity, Iris.ai, Scholarcy, Writefull, Kaggle), and Papers with Code now redirects to
Hugging Face Papers. They stay out until their facts can be read, rather than being guessed.

**Later additions, at your request:** browser extensions and journal-quality tools
(2026-12-28, 42 tools), then 6 writing tools on 2026-12-29: Grammarly, Paperpal, Trinka,
DeepL Write, ProWritingAid, Hemingway Editor (48 tools). QuillBot, Turnitin and
iThenticate refused the page reader (403), so they stay out until their facts can be read.

Tasks 1–5 don't need the AI. Task 6 needs one day's AI calls.

## Not in this phase

User-submitted tools, ratings or reviews; tool prices in other currencies; a public link for
any other project (only the demo is public).
