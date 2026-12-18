# Phase 0 report: can an LLM extract evidence-linked fields?

Date: 2026-12-19. **Status: finished, except for the human check in section 4.**

## 1. Short answer

- **Finding information: promising.** On three papers the prompt was not tuned on, Gemini found 75 of the 77 names in the answer keys and listed no names outside them.
- **Evidence: not good enough yet.** Only 100 of 140 quotes (71%) could be verified. The target was 95%.
- **Main cause:** 35 of the 40 failures are names from tables, where Gemini quoted only the name. This needs a fix before Phase 3.
- **How far to trust this:** Claude wrote the answer keys and no person has checked them. Precision and recall below show how far two AI models agree. **They are not accuracy.** Only the quote check is independent.

## 2. Setup

| | |
|---|---|
| Model | `gemini-3.8-flash`, thinking `medium`, free tier |
| Prompt | version 3, locked before the test papers were run |
| Tuning papers | `resnet`, `multilingual-ids` |
| Test papers, one run each | `progress`, `ontology`, `chest-xray` |
| Raw results | `eval/results/` |

## 3. Scores

### Test papers (the ones that count)

| Measure | Result | Target |
|---|---|---|
| Quotes verified | 100 of 140 (71%) | 95%, **missed** |
| Precision, names (against Claude's keys, not accuracy) | 86 of 86 (100%) | 85% |
| Recall, names (against Claude's keys, not accuracy) | 75 of 77 (97%) | 75% |

Names are models, datasets and metrics. Optional key entries count for precision but not for recall. Five repeated names are left out of precision.

| Paper | Quotes verified | Precision, names* | Recall, names* | Tokens in / out |
|---|---|---|---|---|
| `progress` (2019, probably in training data) | 42 of 45 (93%) | 29 of 29 | 29 of 29 | 17,103 / 4,871 |
| `ontology` (2026) | 30 of 62 (48%) | 44 of 44 | 37 of 37 | 12,205 / 5,518 |
| `chest-xray` (2026) | 28 of 33 (85%) | 13 of 13 | 9 of 11 | 10,870 / 5,109 |

| Field | Quotes verified | In the key* | Key entries found* |
|---|---|---|---|
| Models | 27 of 56 (48%) | 55 of 55 | 44 of 46 |
| Datasets | 19 of 21 (90%) | 21 of 21 | 21 of 21 |
| Metrics | 9 of 14 (64%) | 10 of 10 | 10 of 10 |
| Limitations | 10 of 11 (91%) | 7 of 11 | 7 of 7 |
| Future work | 8 of 9 (89%) | 9 of 9 | 9 of 9 |
| Research problem | 4 of 5 (80%) | no key | no key |
| Method | 8 of 9 (89%) | no key | no key |
| Findings | 15 of 15 (100%) | no key | no key |

\* Claude wrote the keys, so this is agreement between two AI models, not accuracy. For limitations and future work, Claude also decided which statements match (`eval/matches.csv`). The four limitations outside the keys are not necessarily wrong: a person judges them in section 4.

### Tuning papers (expected to look better)

| Paper | Quotes verified | Precision, names* | Recall, names* | Tokens in / out |
|---|---|---|---|---|
| `resnet` (2015, probably in training data) | 45 of 47 (96%) | 33 of 34 | 30 of 32 | 20,438 / 5,019 |
| `multilingual-ids` (2026) | 29 of 29 (100%) | 11 of 12 | 9 of 10 | 7,972 / 3,349 |

One `multilingual-ids` miss is only wording: "Prefix consistency at depth d" instead of "prefix consistency". The keys were not changed after seeing the answers.

### Cost

Nothing was paid. A paper needed 8,000 to 20,000 tokens in and 3,000 to 6,000 out, including thinking. The price on a paid tier has not been worked out.

## 4. Statements marked by a person

**Not finished: 3 of 33 statements were judged** (1 correct, 1 partial, 1 wrong), all from `chest-xray`. That is too few to say anything about quality.

Claude disagrees with the "wrong" mark: the statement is almost the same as a sentence in the paper's abstract. The mark was left as the person gave it (`eval/marks.csv`).

So **the quality of the research problem, method and findings is unknown.** The papers were too specialised for this check. Before Phase 3, someone should judge papers from a field they know. `uv run python -m eval.mark` continues where it stopped.

## 5. Worst failures

1. **Names from tables (35 of 40 failed quotes).** Gemini quoted `E5-small` instead of a sentence or table row. Our checker needs four words, because a short quote proves little. All 35 names really are printed on the page Gemini gave, so they were not invented.
2. **Interrupted sentences and other mismatches (5 of 40).** Some sentences are broken by a footnote, page break or table in the PDF text. The checker is right to refuse text it cannot find.
3. **The authors' own method was missed as a model** in `chest-xray` ("Full Model" and "CXR-CLIP + Bridge").
4. **A real quote can still be weak evidence.** In an early run, the quote for ResNet-18 did not mention ResNet-18. The quote check cannot see this.

## 6. Ways to fix table evidence

| Option | Good | Bad |
|---|---|---|
| A. Ask the LLM to quote the whole table row | Only a prompt change | Rows are often broken apart in PDF text |
| **B. Our code finds the name on the page and shows it as "found in table", separate from "verified" (recommended)** | Honest, and links to the right place | Shows that the name is there, not that the authors used it |
| C. Accept short quotes as verified | Easy | Breaks the evidence rule. Not recommended |

The fix must be tested on **new** papers. These three have now been seen, so they can't give a fair result again.

## 7. Limits of this test

- Three test papers and one run each show a direction, not proof.
- All papers are computer science, in English, with selectable text.
- The answer keys need a check by a person before any accuracy figure is published.
- The free tier may use what we send to improve Google's products, so it can't be used for PDFs from real users.

## 8. Recommendation

Start Phase 1: login, projects, search and upload don't depend on the LLM. Before Phase 3, fix table evidence, test on new papers, finish a human check and choose an LLM setup that keeps users' PDFs private.
