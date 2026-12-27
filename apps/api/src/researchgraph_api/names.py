"""When two written names are the same thing. No AI: plain rules, so the result is free and
predictable. See docs/PLAN_PHASE5.md.

- Same key (case, spaces and punctuation ignored): the same entity, merged automatically.
- Three rules only *suggest* a merge; the user decides:
  abbreviation in brackets, initials, and a variant that starts with the whole name.
"""

import itertools
import re
import unicodedata

# Words that initials often skip: "Bidirectional Encoder Representations from Transformers"
# is BERT. Letters from inside words (BLEU, from "biLingual") are not found.
SKIPPABLE = {"a", "an", "and", "by", "for", "from", "in", "of", "on", "the", "to", "via", "with"}
_BRACKETED = re.compile(r"^(?P<long>.+?)\s*\((?P<short>[^()]+)\)\s*$")
_WORD = re.compile(r"[^\W_]+", re.UNICODE)


def key(name: str) -> str:
    """ "ResNet-50", "resnet 50" and "ResNet50" all give "resnet50"."""
    text = unicodedata.normalize("NFKC", name).casefold()
    return "".join(_WORD.findall(text))


def _initials(long_name: str) -> set[str]:
    """Every way the name's initials can be read: a hyphenated word gives one letter or
    one per part ("pre-training": p or pt), and small words may be skipped."""
    options: list[list[str]] = []
    for word in long_name.split():
        parts = [p for p in re.split(r"[-/]", word) if _WORD.search(p)]
        if not parts:
            continue
        letters = [key(p)[:1] for p in parts]
        choices = {letters[0], "".join(letters)}
        if word.casefold() in SKIPPABLE:
            choices.add("")
        options.append(sorted(choices))
    if not 2 <= len(options) <= 12:
        return set()
    return {"".join(combo) for combo in itertools.product(*options)}


def _looks_like_abbreviation(name: str) -> bool:
    """ "CLIP", "BLEU", "mAP": short, one word, more than one capital."""
    letters = re.sub(r"[^A-Za-z]", "", name)
    return (
        " " not in name.strip()
        and 2 <= len(letters) <= 10
        and sum(c.isupper() for c in letters) >= 2
    )


def _starts_with_name(longer: str, shorter: str) -> bool:
    """ "CLIP ViT-L/14" starts with the whole name "CLIP" (not "CLIPS")."""
    a, b = longer.strip().casefold(), shorter.strip().casefold()
    return len(b) >= 3 and len(a) > len(b) and a.startswith(b) and not a[len(b)].isalnum()


def why_same(a: str, b: str) -> str | None:
    """Why two names may be the same thing ('abbreviation', 'initials', 'variant'), or None.
    Names with the same key are already one entity and aren't asked about."""
    ka, kb = key(a), key(b)
    if not ka or not kb or ka == kb:
        return None
    for name, other in ((a, b), (b, a)):
        match = _BRACKETED.match(name)
        if match and key(other) in {key(match["long"]), key(match["short"])}:
            return "abbreviation"
    for name, other in ((a, b), (b, a)):
        if _looks_like_abbreviation(other) and key(other) in _initials(name):
            return "initials"
    for name, other in ((a, b), (b, a)):
        if _starts_with_name(name, other):
            return "variant"
    return None
