# Section headings: answer key

Phase 2 finds the sections of each paper from its headings. This folder holds the true headings
of the 10 eval papers, so we can measure how often the detector is right.

**Order matters:** these keys were written by Claude from the PDF text **before** the detector
was written or tuned, and then checked by a person against the PDFs. The detector must never be
tuned by looking at these files' differences one by one in a way that only fits these papers.

## What counts as a heading

- **Level 1:** a section, such as `1 Introduction`, `Abstract`, `References`, `Appendix A`.
- **Level 2:** a sub-section, such as `3.2 Training`.
- **Not counted:** deeper levels (`3.2.1 ...`), headings run into the start of a paragraph
  (such as a bold `Residual Representations.` followed by text on the same line), figure and
  table captions, the paper's title, and running page headers.

## File format

One TOML file per paper, named like its PDF in `../papers/`:

```toml
paper = "resnet"
written_by = "Claude, from the PDF text"
checked_by = ""          # the person who checked it against the PDF, once done

[[heading]]
page = 1                 # 1 is the first page of the PDF
level = 1
text = "1. Introduction" # exactly as printed, including its number
```

## How to check a file

Open the PDF next to the file. For each heading: is it really a heading, on that page, at that
level, with that text? Is any heading missing? Fix the file (or tell Claude), then put your name
in `checked_by`.

## The papers

The 5 papers of the extraction test (see `../README.md`) plus 5 more, used **only** for
headings, chosen for layouts the first 5 don't have:

| Name | Paper | Layout |
|---|---|---|
| `attention` | [Attention Is All You Need](https://arxiv.org/abs/1706.03762v1) | NeurIPS, one column, PDF bookmarks |
| `adam` | [Adam: A Method for Stochastic Optimization](https://arxiv.org/abs/1412.6980v1) | one column, headings in capitals, not bold |
| `dg-survey` | [Domain Generalization: A Survey](https://arxiv.org/abs/2103.02503v1) | long journal survey, numbers printed apart from headings |
| `lost-dg` | [In Search of Lost Domain Generalization](https://arxiv.org/abs/2007.01434v1) | ICLR-style, long appendix |
| `physics-ml` | [Machine learning and the physical sciences](https://arxiv.org/abs/1903.10563v1) | physics journal, Roman-numeral headings |

Download them (the versions matter: other versions have different pages):

```bash
while read -r name id; do
  curl -fsSL -C - --retry 3 -o "eval/papers/$name.pdf" "https://export.arxiv.org/pdf/$id" && echo "$name"
  sleep 3
done <<'LIST'
attention 1706.03762v1
adam 1412.6980v1
dg-survey 2103.02503v1
lost-dg 2007.01434v1
physics-ml 1903.10563v1
LIST
```

## Measuring the detector

```bash
uv run python -m eval.check_headings            # every key heading is on its page
uv run python -m eval.score_headings            # table per paper, precision, recall, levels
uv run python -m eval.score_headings --details  # each wrong and missed heading
```

A heading is right when its page and its text match (number, spaces and case ignored).
