# Extraction test

This folder measures how well the LLM extracts information from papers. A person writes the
correct answers first (the answer key). Later, a script compares the LLM's answers with them.

- `papers/`: the PDFs. Git ignores this folder because papers are copyrighted.
- `gold/`: one answer key per paper. `_template.toml` is the blank form.

## The papers

| Name | Paper | Pages | Layout | Split |
|---|---|---|---|---|
| `resnet` | [Deep Residual Learning for Image Recognition](https://arxiv.org/abs/1512.03385v1) | 12 | CVPR, two columns | tune |
| `multilingual-ids` | [Do Multilingual Encoders Produce Language-Consistent Semantic IDs?](https://arxiv.org/abs/2610.01139v1) | 7 | ACL, two columns | tune |
| `lora` | [LoRA: Low-Rank Adaptation of Large Language Models](https://arxiv.org/abs/2106.09685v2) | 26 | ICLR, one column, long appendix | tune |
| `bert` | [BERT: Pre-training of Deep Bidirectional Transformers](https://arxiv.org/abs/1810.04805v2) | 16 | ACL, two columns | test |
| `gcn` | [Semi-Supervised Classification with Graph Convolutional Networks](https://arxiv.org/abs/1609.02907v4) | 14 | ICLR, one column, many formulas | test |
| `checklist` | [Beyond Accuracy: Behavioral Testing of NLP Models with CheckList](https://arxiv.org/abs/2005.04118v1) | 11 | ACL, two columns, large tables | test |
| `progress` | [Are We Really Making Much Progress?](https://arxiv.org/abs/1907.06902v3) | 10 | ACM, two columns | test |
| `ontology` | [Do General NLP Embeddings Capture Ontological Reasoning?](https://arxiv.org/abs/2609.00177v1) | 7 | ACM, two columns | test |
| `chest-xray` | [Text-Bridged Contrastive Pretraining with Privileged CT Information](https://arxiv.org/abs/2612.22637v1) | 6 | IEEE, two columns | test |
| `bone-age` | [Uncertainty-Aware Bone Age Assessment](https://arxiv.org/abs/2612.23199v1) | 11 | Springer, one column | test |

- **tune:** used while improving the prompt. **test:** run once, at the end. The split is fixed
  before any results exist, so we can't choose the papers that make the score look good.
- Four papers are from late 2026. The LLM has probably seen the famous ones during training, so
  the report will show the famous and the recent papers separately.

Download them all (the version numbers matter, because other versions have different pages):

```bash
mkdir -p eval/papers
while read -r name id; do
  curl -fsSL -o "eval/papers/$name.pdf" "https://arxiv.org/pdf/$id" && echo "$name"
  sleep 3
done <<'EOF'
resnet 1512.03385v1
multilingual-ids 2610.01139v1
lora 2106.09685v2
bert 1810.04805v2
gcn 1609.02907v4
checklist 2005.04118v1
progress 1907.06902v3
ontology 2609.00177v1
chest-xray 2612.22637v1
bone-age 2612.23199v1
EOF
```

## Fill in an answer key

```bash
cp eval/gold/_template.toml eval/gold/resnet.toml
# read eval/papers/resnet.pdf and fill in the file
uv run python -m eval.check_gold resnet
```

Rules:

1. **Use only the PDF.** Don't ask an AI about the paper or read a summary first.
2. **Copy the quote from the PDF, don't retype it.** Use one continuous sentence. Line breaks
   inside it are fine. Avoid sentences with formulas, and avoid table cells.
3. **Page 1 is the first page of the PDF.** Ignore the numbers printed on the paper.
4. **Models, datasets and metrics: list every one**, including those in the appendix. If one is
   missing here, a correct LLM answer is counted as wrong.
5. **Models: include a baseline only if the authors ran it themselves.** Leave it out if they only
   copied its scores from another paper.
6. **One name per entry.** Put other names for the same thing in `aliases`. Versions with their own
   results, such as a small and a large model, are separate entries.
7. **Problem, method, findings, limitations, future work:** one plain sentence per entry, in your
   own words.
8. **Limitations and future work: only what the authors say.** If they say nothing, delete the
   block and add the field to `not_stated`.

Example, from a paper that doesn't exist:

```toml
title = "TinyNet: Small Networks for Bird Photos"
source = "invented example"
split = "tune"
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
