# Phase 5 plan: Entity merging and the project graph

**Status (2026-12-28):** wireframes approved ("build it nicely, more attractive"). Tasks 1–4 built; Task 5 (check on the live site) waiting for you.

## Goal

1. One node per thing, not per spelling: "CLIP", "CLIP ViT-L/14" and "Contrastive
   Language-Image Pre-training" can become one entity with aliases, when the user agrees.
2. A graph of the project: papers linked to the models, datasets, metrics and methods they
   use. Every edge links to the item (quote and page) it comes from.

## How names become entities (no AI, so free and predictable)

- Only the name fields become entities: models, datasets, metrics. Methods are sentences
  ("Residual learning with shortcut connections"), so each paper's method stays on its own
  paper node's panel instead of becoming a shared node that would never match another.
  The graph's node types are therefore paper, model, dataset and metric.
- **Same name, written differently, is merged automatically**: case, spaces, hyphens and
  punctuation are ignored ("ResNet-50" = "resnet 50" = "ResNet50"). Nothing else is merged
  without the user.
- **Suggested merges** (the user accepts or rejects each one):
  - an abbreviation in brackets: "Contrastive Language-Image Pre-training (CLIP)" and "CLIP";
  - initials: "contrastive language-image pre-training" and "CLIP";
  - a variant: "CLIP ViT-L/14" starts with the whole name "CLIP".
  A rejected suggestion is never suggested again. Suggestions are only within one type
  (a model is never merged with a dataset).
- **Corrections survive re-processing**: merges are stored as aliases of the entity, so a
  name read again later joins the same entity.

## Database changes (one migration)

| Table | Contents |
|---|---|
| `entities` | project, type (`model`, `dataset`, `metric`), canonical name |
| `entity_aliases` | entity, the name as written, its normalised key (unique per project and type) |
| `edges` | project, paper, entity, `evidence_id` → the extracted item it comes from |
| `merge_rejections` | project, type, the two keys ("not the same"); suggestions themselves are computed when asked, so they are never stale |

RLS on; only the API reads and writes (like Phase 3's tables).

## When the graph is built

The API rebuilds a project's edges from its items when the Graph tab is opened (it is quick:
100 papers have a few thousand items). Entities and aliases are kept, so merges stay; edges
whose item was removed disappear; new names get entities and are checked for suggestions.
This runs in the API rather than the worker because corrections happen in the API, and the
graph should show them at once.

## API

| Endpoint | Purpose |
|---|---|
| `GET /projects/{id}/graph` | Rebuilds, then returns nodes (papers and entities, with how many papers each) and edges |
| `GET /projects/{id}/entities/{entity_id}` | An entity's aliases and its papers, each with the item's value, page and evidence |
| `GET /projects/{id}/merge-suggestions` | Suggested pairs, with both names, the reason and how many papers use each |
| `POST /projects/{id}/merges {a, b}` | Merges: b's aliases and edges move to a; a's name stays |
| `POST /projects/{id}/merge-rejections {a, b}` | "Not the same": never suggested again |
| `PATCH /projects/{id}/entities/{entity_id} {name}` | Choose the name shown (one of its aliases) |

## Screen 8: Project › Graph tab

```
+------------------------------------------------------------------------------+
| Papers  Compare  [Graph]  Notes                                               |
|------------------------------------------------------------------------------|
| Show: [x] Papers [x] Models [x] Datasets [x] Metrics    [Merge names (3)]     |
|------------------------------------------------------------+-----------------|
|                                                            | ImageNet         |
|     (ResNet paper)──────(ImageNet)──────(ViT paper)        | dataset · 2 papers|
|           │                  ╲                             | Also written as: |
|       (ResNet-152)          (top-1 accuracy)               |  ImageNet-1k     |
|                                                            |                  |
|   Cytoscape: papers are squares, entities are circles      | ResNet (2015)    |
|   coloured by type; size grows with the number of papers   |  "We train on    |
|                                                            |  ImageNet…" p.5 ✓|
|                                                            | ViT (2021) ...   |
+------------------------------------------------------------+-----------------+
       graph ~70%                                                 side panel ~30%
```

- Click a node: the side panel shows it. For an entity: its aliases and every paper that
  uses it, each with the value, page and badge, linking to the quote (`?item=`). For a paper:
  its method and a link to its page.
- Unverified edges are drawn dashed, never like confirmed ones.
- Filters by node type; a legend for the colours and shapes.
- States: loading (skeleton), empty (no names extracted yet: explains, links to Papers),
  error (message and Retry), filled.

## Screen 9: Merge panel (a dialog from "Merge names")

```
+---------------------------------------------------------------+
| Merge names                                                    |
| These look like the same thing. Merging joins their papers.    |
|---------------------------------------------------------------|
| MODEL                                                          |
| "CLIP" (3 papers)  ⇄  "Contrastive Language-Image             |
|  Pre-training (CLIP)" (1 paper)                               |
| Why: abbreviation in brackets         [Merge]  [Not the same] |
|---------------------------------------------------------------|
| MODEL                                                          |
| "CLIP" (3 papers)  ⇄  "CLIP ViT-L/14" (1 paper)               |
| Why: a variant of the same name        [Merge]  [Not the same] |
+---------------------------------------------------------------+
```

- After a merge the canonical name is the one used by more papers; the entity's panel can
  change it.
- The entity's panel also has "Same as another model/dataset/metric?" for merges the rules
  didn't suggest, with a confirm step (a merge can't be undone yet).

## What was built for Screen 8 (beyond the wireframe)

- Each type has its own colour **and shape** (paper: rounded square, model: circle,
  dataset: hexagon, metric: diamond), so the graph also works for colour-blind readers.
  Amber is not used: it stays reserved for warnings.
- Clicking a node fades everything except it and its neighbours.
- "Find a name…" search (also the keyboard route into the graph), zoom and fit buttons,
  a legend, and an overview panel (most shared names, links found in the PDF).

## Tasks

| # | Task | What you can check |
|---|---|---|
| 1 | **Migration and name rules**: tables; the normaliser and the three suggestion rules, with tests on real names from the eval papers | Tests pass; the migration is applied to Supabase |
| 2 | **API**: rebuild, graph, entity, suggestions, accept, reject, rename, with tests (ownership, merges survive a rebuild, rejected stays rejected) | Tests pass |
| 3 | **Graph tab** with Cytoscape.js (MIT licence), filters, side panel, the 4 states | Click ImageNet: both papers and their quotes |
| 4 | **Merge panel** | Merge two names: one node, both papers |
| 5 | **Phase check** on the live site | You decide whether Phase 5 is done |

## Not in this phase

A graph across projects, author graphs, links between papers by citation (out of scope in
CLAUDE.md). Method sentences as shared nodes (see above).
