"""Reads the DOI, arXiv ID or OpenAlex ID that a user pastes, in any common form."""

import re
from dataclasses import dataclass
from typing import Literal
from urllib.parse import unquote

DOI = re.compile(r"^10\.\d{4,9}/\S+$")
# New style since 2007: 0704.0001, with 5 digits after the dot since 2015: 1512.03385.
# Old style: hep-th/9711200 or math.GT/0309136.
ARXIV_NEW = re.compile(r"^(0[7-9]|1[0-4])\d{2}\.\d{4}$|^(1[5-9]|[2-9]\d)\d{2}\.\d{5}$")
ARXIV_OLD = re.compile(r"^[a-z][a-z-]*(\.[A-Z]{2})?/\d{7}$")
OPENALEX = re.compile(r"^W\d{1,12}$")


@dataclass(frozen=True)
class Identifier:
    kind: Literal["doi", "arxiv", "openalex"]
    value: str

    @property
    def openalex_key(self) -> str:
        """How the OpenAlex single-paper endpoint wants it: /works/<key>."""
        return self.value if self.kind == "openalex" else f"{self.kind}:{self.value}"


def parse_identifier(text: str) -> Identifier | None:
    """None if the text is not a DOI, arXiv ID or OpenAlex ID."""
    text = text.strip()

    doi_url = re.sub(r"^(https?://)?(dx\.)?doi\.org/", "", text, flags=re.I)
    doi = unquote(doi_url) if doi_url != text else re.sub(r"^doi:\s*", "", text, flags=re.I)
    if DOI.match(doi):
        # DOIs ignore case, and our database stores them in lower case.
        return Identifier("doi", doi.lower())

    arxiv = re.sub(r"^(https?://)?(www\.|export\.)?arxiv\.org/(abs|pdf)/", "", text, flags=re.I)
    arxiv = re.sub(r"^arxiv:\s*", "", arxiv, flags=re.I)
    arxiv = re.sub(r"(v\d+)?(\.pdf)?$", "", arxiv)
    if ARXIV_NEW.match(arxiv) or ARXIV_OLD.match(arxiv):
        return Identifier("arxiv", arxiv)

    openalex = re.sub(r"^(https?://)?(api\.)?openalex\.org/(works/)?", "", text, flags=re.I)
    if OPENALEX.match(openalex.upper()):
        return Identifier("openalex", openalex.upper())
    return None
