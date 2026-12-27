"""The name rules of Phase 5 (no database)."""

import pytest
from researchgraph_api.names import key, why_same


def test_one_key_for_spellings_of_one_name():
    assert key("ResNet-50") == key("resnet 50") == key("ResNet50") == "resnet50"
    assert key("ImageNet") == key("imagenet")
    # Digits are kept, so these stay apart.
    assert key("ResNet-50") != key("ResNet-101")


@pytest.mark.parametrize(
    ("a", "b", "reason"),
    [
        # The three spellings in CLAUDE.md.
        ("Contrastive Language-Image Pre-training (CLIP)", "CLIP", "abbreviation"),
        ("contrastive language-image pre-training", "CLIP", "initials"),
        ("CLIP ViT-L/14", "CLIP", "variant"),
        ("Bidirectional Encoder Representations from Transformers", "BERT", "initials"),
        ("Long Short-Term Memory", "LSTM", "initials"),
        ("mean Average Precision", "mAP", "initials"),
        ("BERT-base", "BERT", "variant"),
        ("ImageNet (ILSVRC)", "ILSVRC", "abbreviation"),
    ],
)
def test_suggested_merges(a, b, reason):
    assert why_same(a, b) == reason
    assert why_same(b, a) == reason


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("ResNet-50", "resnet 50"),  # same key: already one entity
        ("CLIPS", "CLIP"),  # not the whole name
        ("ViT", "VGG"),
        ("accuracy", "AUC"),
        ("Drebin", "AMD"),
        ("Top-1 accuracy", "Top-5 accuracy"),
    ],
)
def test_no_suggestion(a, b):
    assert why_same(a, b) is None
