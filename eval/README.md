# Extraction test

This folder measures how well the LLM extracts information from papers. The correct answers (the
answer key) are written first. Later, a script compares the LLM's answers with them.

> **The current answer keys were written by Claude, an AI model. The model being tested is Gemini.** They
> were written from the full papers before any extraction was run, but no person has checked them.
> Scores against them show how far Gemini agrees with Claude, not how accurate it is. Each file
> says who wrote it in `labelled_by`.

The key covers models, datasets, metrics, limitations and future work. It leaves out the research
problem, method and findings: a person marks the LLM's answers for those afterwards.

- `papers/`: the PDFs. Git ignores this folder because papers are copyrighted.
- `gold/`: one answer key per paper. `_template.toml` is the blank form.

## The papers

| Name | Paper | Pages | Layout | Split |
|---|---|---|---|---|
| `resnet` | [Deep Residual Learning for Image Recognition](https://arxiv.org/abs/1512.03385v1) | 12 | CVPR, two columns | tune |
| `multilingual-ids` | [Do Multilingual Encoders Produce Language-Consistent Semantic IDs?](https://arxiv.org/abs/2610.01139v1) | 7 | ACL, two columns | tune |
| `progress` | [Are We Really Making Much Progress?](https://arxiv.org/abs/1907.06902v3) | 10 | ACM, two columns | test |
| `ontology` | [Do General NLP Embeddings Capture Ontological Reasoning?](https://arxiv.org/abs/2609.00177v1) | 7 | ACM, two columns | test |
| `chest-xray` | [Text-Bridged Contrastive Pretraining with Privileged CT Information](https://arxiv.org/abs/2612.22637v1) | 6 | IEEE, two columns | test |

- **tune:** used while improving the prompt. **test:** run once, at the end. The split is fixed
  before any results exist, so we can't choose the papers that make the score look good.
- Three papers are from late 2026. The LLM has probably seen the two older ones during training, so
  the report will show the two groups separately.

Download them all (the version numbers matter, because other versions have different pages):

```bash
mkdir -p eval/papers
while read -r name id; do
  curl -fsSL -o "eval/papers/$name.pdf" "https://arxiv.org/pdf/$id" && echo "$name"
  sleep 3
done <<'EOF'
resnet 1512.03385v1
multilingual-ids 2610.01139v1
progress 1907.06902v3
ontology 2609.00177v1
chest-xray 2612.22637v1
EOF
```

## Run the extraction

The test uses Google Gemini's free tier. Put `GEMINI_API_KEY` in `.env` first, and don't set up
billing for that key. Google uses free-tier data to improve its products, so send only public
papers.

```bash
uv run --env-file .env python -m eval.run                 # only count the tokens
uv run --env-file .env python -m eval.run resnet --run    # extract one paper
uv run --env-file .env python -m eval.run resnet --show   # print the saved result
```

Results are saved in `eval/cache/`, which Git ignores. The same request is never sent twice.
The test papers need `--split test`, so they can't be run by accident while tuning.

## Score the results

```bash
uv run python -m eval.score    # compare the final results with the answer keys
uv run python -m eval.mark     # a person judges what code can't score
```

- `results/`: the final result for each paper, extracted with prompt version 3.
- `matches.csv`: which key entry each limitation and future work statement matches, and who decided.
- `marks.csv`: a person's judgements, saved by `eval.mark`.

The report is in [docs/EVAL_PHASE0.md](../docs/EVAL_PHASE0.md).

## Fill in an answer key

```bash
cp eval/gold/_template.toml eval/gold/resnet.toml
# read eval/papers/resnet.pdf and fill in the file
uv run python -m eval.check_gold resnet
```

Rules:

1. **Use only the PDF.** A person labelling a paper shouldn't ask an AI about it or read a summary
   first. Set `labelled_by` to whoever wrote the answers.
2. **Copy the quote from the PDF, don't retype it.** Use one continuous sentence. Line breaks
   inside it are fine. Avoid sentences with formulas. Use a table row only if the name
   appears nowhere else.
3. **Page 1 is the first page of the PDF.** Ignore the numbers printed on the paper.
4. **Models, datasets and metrics: list every one**, including those in the appendix. If one is
   missing here, a correct LLM answer is counted as wrong.
5. **Models: include a baseline only if the authors ran it themselves.** Leave it out if they only
   copied its scores from another paper.
6. **One name per entry.** Put other names for the same thing in `aliases`. Versions with their own
   results, such as a small and a large model, are separate entries.
7. **Mark borderline entries with `optional = true`:** family names ("ResNet" next to "ResNet-50"),
   unnamed ablations, and tools used to prepare data. They are accepted if the LLM gives them, but
   not counted as missed if it doesn't.
8. **Limitations and future work:** one plain sentence per entry, in your own words.
9. **Limitations and future work: only what the authors say.** If they say nothing, delete the
   block and add the field to `not_stated`.

Example, from a paper that doesn't exist:

```toml
title = "TinyNet: Small Networks for Bird Photos"
source = "invented example"
split = "tune"
labelled_by = "person"
not_stated = ["future_work"]

[[datasets]]
value = "BirdSet-100"
aliases = ["BirdSet"]
page = 4
quote = '''
We evaluate TinyNet on BirdSet-100, which contains
photos of 100 bird species.
'''

[[limitations]]
value = "It was only tested on photos taken in daylight."
page = 7
quote = '''
Our experiments only cover photos taken in daylight.
'''
```

## Phase 3: a person's own check (`person/`)

Two papers chosen by the person from their own field, never used before:

| Name | Paper | Kind |
|---|---|---|
| `clip-dg-survey` | [CLIP-Powered Domain Generalization and Domain Adaptation: A Comprehensive Survey](https://arxiv.org/abs/2504.14280v2) | survey |
| `admat` | [AdMat: A CNN-on-Matrix Approach to Android Malware Detection and Classification](https://doi.org/10.1109/ACCESS.2021.3063748) (IEEE Access, CC BY) | method |

```bash
curl -fsSL -o eval/papers/clip-dg-survey.pdf https://export.arxiv.org/pdf/2504.14280v2
curl -fsSL -o eval/papers/admat.pdf https://ieeexplore.ieee.org/ielx7/6287639/9312710/09369367.pdf
```

The person writes a short answer key in `person/<name>.toml` **before** seeing any AI output, and
sets `finished = true`. The tool measures both directions: AI answers the person marks wrong,
and entries of the person's list (plus anything added while marking) that the AI missed.

```bash
uv run --env-file .env python -m eval.person_check check   # is the key complete?
uv run --env-file .env python -m eval.person_check run     # extract, only for finished keys
uv run --env-file .env python -m eval.person_check mark    # judge; q stops, run again to resume
uv run --env-file .env python -m eval.person_check score   # results per field
```

## Evidence check (Phase 3, Task 4)

How many of the AI's items our code can confirm, on 5 papers the prompt was never tuned on
(the 2 of the person check, plus LoRA, ViT and DistilBERT from arXiv). Each item gets the
badge the website shows, by the worker's own rules: verified, found in a table, or unverified.

```bash
uv run --env-file .env python -m eval.evidence_check run            # 1 AI request per paper
uv run --env-file .env python -m eval.evidence_check report --show  # numbers, then each unverified item
```

The free tier allows 20 requests a day, so `run` stops at the first "limit reached".
Download the 3 arXiv PDFs into `eval/papers/` as `lora.pdf` (2106.09685), `vit.pdf`
(2010.11929) and `distilbert.pdf` (1910.01108).
