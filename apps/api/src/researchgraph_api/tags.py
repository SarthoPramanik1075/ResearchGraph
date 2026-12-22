"""Tags on papers and notes: at most 20, each 1 to 40 characters."""

from typing import Annotated

from pydantic import AfterValidator, Field, StringConstraints

Tag = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


def without_repeats(tags: list[str]) -> list[str]:
    """The same tag in another case is kept once: "NLP" and "nlp" are one tag."""
    kept: list[str] = []
    for tag in tags:
        if tag.casefold() not in (t.casefold() for t in kept):
            kept.append(tag)
    return kept


Tags = Annotated[list[Tag], Field(max_length=20), AfterValidator(without_repeats)]
