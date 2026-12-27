"""Finds a free, legal copy of a paper online: arXiv first, then repositories, then
open-access publisher copies that OpenAlex lists. See docs/PLAN.md.

The PDF is read but not stored (we keep its text, fingerprint and link).
"""

import logging
import re
import time
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

from .pdf_text import PaperLayout, PdfError, read_layout

MAX_BYTES = 20 * 1024 * 1024
# Polite: who we are, and where to read about us.
USER_AGENT = "ResearchGraph/0.1 (+https://github.com/SarthoPramanik1075/ResearchGraph)"
# Seconds between two requests to the same site. arXiv asks for one every 3 seconds.
GAP_SECONDS = {"export.arxiv.org": 3.0}
DEFAULT_GAP = 1.0
# How much of the title must appear on the first pages for the PDF to count as this paper.
TITLE_SHARE = 0.8

log = logging.getLogger(__name__)


class TryLater(Exception):
    """A site didn't answer properly. Worth trying again later; the message says why."""


@dataclass(frozen=True)
class FreePdf:
    url: str
    data: bytes
    layout: PaperLayout


class _Skip(Exception):
    """This link isn't usable (not a PDF, too big, another paper). Try the next one."""


class FreePdfFinder:
    def __init__(
        self,
        http: httpx.Client,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self._http = http
        self._clock = clock
        self._sleep = sleep
        self._last_request: dict[str, float] = {}

    def find(self, title: str, arxiv_id: str | None, oa_locations: list[dict]) -> FreePdf | None:
        """The first copy that is really this paper's PDF. None when no link works.
        Raises TryLater when none worked but at least one site was only temporarily down."""
        temporary: str | None = None
        for url in candidates(arxiv_id, oa_locations):
            try:
                data = self._download(url)
                layout = read_layout(data)
            except _Skip as reason:
                log.info("Skipped %s: %s", url, reason)
                continue
            except PdfError as error:
                log.info("Skipped %s: %s", url, error)
                continue
            except TryLater as error:
                log.info("Not now %s: %s", url, error)
                temporary = str(error)
                continue
            if not title_matches(title, layout):
                log.info("Skipped %s: the title isn't on its first pages", url)
                continue
            return FreePdf(url, data, layout)
        if temporary:
            raise TryLater(temporary)
        return None

    def _download(self, url: str) -> bytes:
        self._wait_for(urlsplit(url).hostname or "")
        try:
            with self._http.stream(
                "GET",
                url,
                headers={"User-Agent": USER_AGENT, "Accept": "application/pdf"},
                follow_redirects=True,
            ) as response:
                if response.status_code == 429 or response.status_code >= 500:
                    raise TryLater(f"A free copy's site answered {response.status_code}.")
                if response.status_code != 200:
                    raise _Skip(f"answered {response.status_code}")
                length = response.headers.get("Content-Length", "")
                if length.isdigit() and int(length) > MAX_BYTES:
                    raise _Skip("over 20 MB")
                chunks, size = [], 0
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise _Skip("over 20 MB")
                    chunks.append(chunk)
        except httpx.TooManyRedirects as error:
            raise _Skip("too many redirects") from error
        except httpx.HTTPError as error:
            raise TryLater(f"A free copy's site didn't answer ({type(error).__name__}).") from error
        data = b"".join(chunks)
        # Many "PDF" links lead to a web page (a login, a cookie wall, a viewer).
        if not data.lstrip()[:5] == b"%PDF-":
            raise _Skip("not a PDF")
        return data

    def _wait_for(self, host: str) -> None:
        gap = GAP_SECONDS.get(host, DEFAULT_GAP)
        last = self._last_request.get(host)
        if last is not None:
            wait = last + gap - self._clock()
            if wait > 0:
                self._sleep(wait)
        self._last_request[host] = self._clock()


def candidates(arxiv_id: str | None, oa_locations: list[dict]) -> list[str]:
    """Links to try, in order: arXiv, repositories, publishers. arXiv links go to
    export.arxiv.org, the address arXiv asks programs to use."""
    urls: list[str] = []
    if arxiv_id:
        urls.append(f"https://export.arxiv.org/pdf/{arxiv_id}")
    ordered = sorted(oa_locations, key=lambda location: location.get("kind") != "repository")
    for location in ordered:
        url = location.get("url")
        if not isinstance(url, str) or not url.startswith(("https://", "http://")):
            continue
        url = _arxiv_export(url)
        if url not in urls:
            urls.append(url)
    return urls


def _arxiv_export(url: str) -> str:
    parts = urlsplit(url)
    if parts.hostname in ("arxiv.org", "www.arxiv.org") and parts.path.startswith("/pdf/"):
        return f"https://export.arxiv.org{parts.path.removesuffix('.pdf')}"
    return url


def title_matches(title: str, layout: PaperLayout) -> bool:
    """Most of the title's words are on the first two pages. Not all: titles with
    formulas or odd characters are written differently in OpenAlex and in the PDF."""
    return title_in_pages(title, [page.text for page in layout.pages])


def title_in_pages(title: str, pages: Sequence[str]) -> bool:
    """title_matches for page texts."""
    wanted = [word for word in _words(title) if len(word) >= 3]
    if not wanted:
        return False
    present = set(_words(" ".join(pages[:2])))
    found = sum(word in present for word in wanted)
    return found / len(wanted) >= TITLE_SHARE


def _words(text: str) -> list[str]:
    # Joins words split across lines with a hyphen, like "resid-\nual".
    text = re.sub(r"-\s*\n\s*", "", unicodedata.normalize("NFKC", text))
    return re.findall(r"[a-z0-9]+", text.casefold())
