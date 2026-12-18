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

## Open questions

- **PyMuPDF licence (decide before the first deployment, Phase 1):** PyMuPDF is offered under the AGPL or a paid commercial licence. Hosting an app that uses it generally means publishing the app's source code. A public repository would fit; a closed one would need a commercial licence or another library.
