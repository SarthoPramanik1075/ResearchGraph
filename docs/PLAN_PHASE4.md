# Phase 4 plan: Comparison

**Status: plan written 2026-12-28. Wireframe waiting for approval. Phase 3's final check
(with the AI) is still open; it is done before Phase 4 is called finished.**

## Goal

Choose papers in a project and see them side by side: method, models, datasets, metrics,
key findings and limitations. Every value in the table links to its evidence (the paper page,
on the quote's page, with the quote highlighted). Export the table as CSV and Markdown.

## What it uses

The items from Phase 3 (`extracted_items`), including the user's corrections. Removed items
are left out. Nothing new is extracted and no AI is called, so comparing is free and instant.

## Database changes

None. The chosen papers live in the page's address (`?papers=id,id,…`), so a comparison can
be bookmarked or refreshed without a new table.

## API

| Endpoint | Purpose |
|---|---|
| `GET /projects/{id}/compare?papers=…` | For each chosen paper (in the order given): title, year, extraction state, and its items for the six fields, with evidence and page. Without `papers`: all the project's papers that have items |
| `GET /projects/{id}/compare.csv?papers=…` | The same table as CSV, one row per paper |
| `GET /projects/{id}/compare.md?papers=…` | The same table as Markdown |

- At most 30 papers at once (a wider table can't be read anyway).
- Only the user's own project; papers from other projects are refused.
- Exports keep the evidence: each value is followed by its page, `WidgetNet (p.3)`.
  Unverified values are marked `(unverified)`, never shown like checked ones.
- CSV is safe for Excel: a value starting with `=`, `+`, `-` or `@` gets a leading `'`, so a
  spreadsheet can't run it as a formula.
- Markdown escapes `|` and line breaks, so a value can't break the table.

## Screen: Project › Compare tab (screen 7)

```
+------------------------------------------------------------------------------+
| Papers  [Compare]  Graph  Notes                                               |
|------------------------------------------------------------------------------|
| [Choose papers (4 of 9) ▾]   [Found in the PDF only]   [Export ▾ CSV | MD]    |
|------------------------------------------------------------------------------|
| Paper          | Method        | Models     | Datasets    | Metrics | ...     |
|----------------+---------------+------------+-------------+---------+---------|
| ResNet (2015)  | Residual      | ResNet-152 | ImageNet    | top-1   |         |
|                | learning p.2✓ | p.6 table  | p.5 ✓       | p.6 ✓   |         |
|                |               | VGG-19 ⚠   |             |         |         |
|----------------+---------------+------------+-------------+---------+---------|
| ViT (2021)     | ...           |            |             |         |         |
| AdMat (2021)   | Not sent to the AI (private) — add fields on its page         |
+------------------------------------------------------------------------------+
   first column stays in place while the table scrolls sideways
```

- Rows are papers, columns are the six fields. Each value is a small link with its page and
  badge (✓ found, "table" for a name on the page, ⚠ unverified and muted). Clicking it opens
  the paper page on that page with the quote highlighted.
- "Choose papers" is a menu with a checkbox per paper (papers without items are listed,
  greyed, with the reason). The choice goes into the address.
- A paper without AI items shows its reason across the row, with a link to its page.
- States: loading (skeleton table), empty (no paper has items yet: explains and links to the
  Papers tab), error (message and Retry), filled.
- Tablet width: the table scrolls sideways; the paper column stays visible.

**Paper page (small change):** it accepts `?item=<id>` and opens with that item's source shown,
so links from the table land on the right quote.

## Tasks

| # | Task | What you can check |
|---|---|---|
| 1 | **API**: compare endpoint and the two exports, with tests (ownership, order, limit, CSV formula guard, Markdown escaping, unverified marked) | Tests pass |
| 2 | **Compare tab**: paper chooser, the table, evidence links, filter, the 4 states; `?item=` on the paper page | Choose 3 papers, click a value: the paper opens at the quote |
| 3 | **Exports in the browser**: CSV and Markdown downloads through the website, like BibTeX | Open the CSV in a spreadsheet and the Markdown in a viewer |
| 4 | **Phase check** on the live site, with real AI items | You decide whether Phase 4 is done |

## Not in this phase

Merging names across papers ("CLIP" and "CLIP ViT-L/14") is Phase 5, so the table shows names
as each paper writes them. No numbers comparison (out of scope in CLAUDE.md).
