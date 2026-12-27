"""Phase 3: the AI step of a job. After a paper's text is stored, ask the AI for the eight
fields, check every quote against the text, and save the items. See docs/PLAN.md.

Order of checks, cheapest first:
1. Public paper? Only papers with a free public copy go to the free AI service, because
   its free tier may use what it is sent. Private uploads are never sent.
2. The right PDF? An uploaded PDF whose title isn't on its first pages waits for the user.
3. Cached? The same file, prompt and model is never sent twice, for any user.
4. The owner's monthly limit, then the whole site's daily limit of AI calls.
"""

import logging
from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from psycopg import Connection
from psycopg.types.json import Jsonb
from researchgraph_schema import PaperExtraction
from researchgraph_schema.extraction import FIELD_NAMES, CheckedItem
from researchgraph_schema.limits import ai_calls_per_day, papers_per_month
from researchgraph_schema.quotes import check_extraction, find_name, locate

from .extraction import PROMPT_VERSION, extract
from .free_pdfs import title_in_pages
from .llm import LLMClient, LLMError, LLMUnavailableError

QUEUE = "papers"
# Long enough for one AI call (the client gives up after 5 minutes).
AI_VISIBILITY = 600
# A busy service is tried again after this long.
BUSY_DELAY = 15 * 60
# After this many waits for the AI service, extraction is given up (the paper stays readable).
MAX_WAITS = 12
# The free tier's daily limit resets at midnight in California.
RESET_ZONE = ZoneInfo("America/Los_Angeles")
# Fields that hold names, which tables often print without a sentence around them.
NAME_FIELDS = ("models", "datasets", "metrics")

PRIVATE = (
    "Not sent to the AI: only papers with a free public copy (arXiv or open access) are. "
    "You can add fields by hand."
)
MISMATCH = (
    "This PDF may not be this paper: its title isn't on the first two pages. "
    "Confirm it to extract it."
)
DAILY_LIMIT = "The AI service's daily limit is used up. Waiting until it resets."
BUSY = "The AI service is busy. Trying again in 15 minutes."
GAVE_UP_WAITING = "The AI service stayed unavailable. Press Read again later."

log = logging.getLogger(__name__)


class Later(Exception):
    """The AI can't be asked now. The job is sent again after ``seconds``."""

    def __init__(self, reason: str, seconds: int):
        super().__init__(reason)
        self.reason = reason
        self.seconds = seconds


def model_key(ai: LLMClient) -> str:
    """Everything that can change an answer, for the cache: model and its settings."""
    return " ".join(f"{name}={value}" for name, value in sorted(ai.settings.items()))


def is_public(arxiv_id: str | None, oa_locations: list | None, origin: str | None) -> bool:
    return bool(arxiv_id) or bool(oa_locations) or origin == "open_access"


def seconds_until_reset(now: datetime) -> int:
    """Until one minute after the next midnight in California."""
    local = now.astimezone(RESET_ZONE)
    midnight = datetime.combine(local.date() + timedelta(days=1), datetime.min.time(), RESET_ZONE)
    return int((midnight - local).total_seconds()) + 60


def extract_paper(
    db: Connection, ai: LLMClient, msg_id: int, message: dict, paper_id: UUID, sha256: str
) -> None:
    """Runs the AI step for a paper whose text is stored. Raises Later when the AI can't be
    asked now; every other outcome is written to papers.extraction."""
    row = db.execute(
        """select p.title, p.arxiv_id, p.oa_locations, p.pdf_confirmed, f.origin, pr.owner_id
           from papers p join projects pr on pr.id = p.project_id
           left join paper_files f on f.paper_id = p.id
           where p.id = %s""",
        [paper_id],
    ).fetchone()
    if row is None:
        return
    title, arxiv_id, oa_locations, pdf_confirmed, origin, owner_id = row
    _drop_other_files(db, paper_id, sha256)

    if not is_public(arxiv_id, oa_locations, origin):
        _set_extraction(db, paper_id, "private", PRIVATE)
        return
    pages = _pages(db, sha256)
    if origin == "upload" and not pdf_confirmed and not title_in_pages(title, pages):
        _set_extraction(db, paper_id, "mismatch", MISMATCH)
        return

    model = model_key(ai)
    cached = db.execute(
        """select id, answer from extractions
           where sha256 = %s and prompt_version = %s and model = %s and answer is not null""",
        [sha256, PROMPT_VERSION, model],
    ).fetchone()
    if cached is not None:
        extraction_id, answer = cached
        log.info("Paper %s: using the stored AI answer.", paper_id)
        _save_items(db, paper_id, extraction_id, PaperExtraction.model_validate(answer), pages)
        return

    allowed = papers_per_month()
    if _papers_this_month(db, owner_id) >= allowed:
        _set_extraction(
            db,
            paper_id,
            "over_quota",
            f"This month's {allowed} AI extractions are used up. They reset on the 1st.",
        )
        return

    waits = int(message.get("waits", 0))
    now = datetime.now(RESET_ZONE)
    if _calls_today(db, now) >= ai_calls_per_day():
        _wait_or_give_up(db, paper_id, waits, Later(DAILY_LIMIT, seconds_until_reset(now)))
        return

    db.execute(
        """update papers set status = 'extracting', status_reason = null,
                             status_changed_at = now()
           where id = %s""",
        [paper_id],
    )
    # Stay hidden from other workers for the whole call.
    db.execute("select pgmq.set_vt(%s, %s, %s)", [QUEUE, msg_id, AI_VISIBILITY])
    log.info("Paper %s: asking the AI.", paper_id)
    try:
        result = extract(ai, pages)
    except LLMUnavailableError as error:
        log.warning("Paper %s: AI unavailable: %s", paper_id, error)
        later = (
            Later(DAILY_LIMIT, seconds_until_reset(datetime.now(RESET_ZONE)))
            if error.limit_reached
            else Later(BUSY, BUSY_DELAY)
        )
        _wait_or_give_up(db, paper_id, waits, later)
        return
    except LLMError as error:
        # The AI answered, but not usefully. The call counts towards the daily limit.
        db.execute(
            """insert into extractions (sha256, prompt_version, model, error, input_tokens,
                                        output_tokens)
               values (%s, %s, %s, %s, %s, %s)""",
            [sha256, PROMPT_VERSION, model, error.reason[:2000], *_tokens(error.usage)],
        )
        _add_usage(db, owner_id, 0, error.usage)
        _set_extraction(db, paper_id, "failed", f"The AI's answer couldn't be used: {error.reason}")
        log.warning("Paper %s: AI answer unusable (%s), tokens %s", paper_id, error, error.usage)
        return

    with db.transaction():
        extraction_id = db.execute(
            """insert into extractions (sha256, prompt_version, model, answer, input_tokens,
                                        output_tokens)
               values (%s, %s, %s, %s, %s, %s)
               on conflict (sha256, prompt_version, model) where answer is not null do nothing
               returning id""",
            [
                sha256,
                PROMPT_VERSION,
                model,
                Jsonb(result.data.model_dump(mode="json")),
                *_tokens(result.usage),
            ],
        ).fetchone()
        if extraction_id is None:
            # Another worker stored the same answer meanwhile: use that one.
            extraction_id = db.execute(
                """select id from extractions where sha256 = %s and prompt_version = %s
                   and model = %s and answer is not null""",
                [sha256, PROMPT_VERSION, model],
            ).fetchone()
        _add_usage(db, owner_id, 1, result.usage)
        _save_items(db, paper_id, extraction_id[0], result.data, pages)
    log.info(
        "Paper %s extracted: %d input and %d output tokens.",
        paper_id,
        result.usage.input_tokens,
        result.usage.output_tokens,
    )


def item_row(field: str, item: CheckedItem, pages: list[str]) -> dict | None:
    """What is stored for one checked item: the evidence is decided here, never by the AI."""
    value = " ".join(item.value.split())[:1000]
    if not value:
        return None
    section = item.section[:300] if item.section else None
    page_ok = 1 <= item.page <= len(pages)
    if item.verified and len(item.quote) <= 2000:
        span = locate(item.quote, pages[item.page - 1])
        return {
            "value": value,
            "quote": item.quote,
            "page": item.page,
            "section": section,
            "evidence": "verified",
            "quote_start": span[0] if span else None,
            "quote_end": span[1] if span else None,
        }
    if field in NAME_FIELDS and page_ok:
        span = find_name(value, pages[item.page - 1])
        if span is not None:
            # The name itself is the evidence: printed on that page, often in a table.
            return {
                "value": value,
                "quote": pages[item.page - 1][span[0] : span[1]],
                "page": item.page,
                "section": section,
                "evidence": "found_in_table",
                "quote_start": span[0],
                "quote_end": span[1],
            }
    return {
        "value": value,
        "quote": item.quote[:2000] or None,
        "page": item.page if page_ok else None,
        "section": section,
        "evidence": "unverified",
        "quote_start": None,
        "quote_end": None,
    }


def _save_items(
    db: Connection,
    paper_id: UUID,
    extraction_id: UUID,
    answer: PaperExtraction,
    pages: list[str],
) -> None:
    """Replaces the AI's items. Items the user edited or removed stay as they are, and the AI
    doesn't add back what the user edited or removed."""
    checked = check_extraction(answer, pages)
    with db.transaction():
        db.execute(
            "delete from extracted_items where paper_id = %s and origin = 'ai' and not hidden",
            [paper_id],
        )
        kept = {
            (field, value)
            for field, value in db.execute(
                """select field, coalesce(ai_value, value) from extracted_items
                   where paper_id = %s""",
                [paper_id],
            ).fetchall()
        }
        for field in FIELD_NAMES:
            position = 0
            for item in getattr(checked, field):
                row = item_row(field, item, pages)
                if row is None or (field, row["value"]) in kept:
                    continue
                kept.add((field, row["value"]))  # the AI listed it twice
                db.execute(
                    """insert into extracted_items (paper_id, field, position, value, quote, page,
                         section, evidence, quote_start, quote_end, origin, extraction_id)
                       values (%(paper)s, %(field)s, %(position)s, %(value)s, %(quote)s,
                         %(page)s, %(section)s, %(evidence)s, %(quote_start)s, %(quote_end)s,
                         'ai', %(extraction)s)""",
                    row
                    | {
                        "paper": paper_id,
                        "field": field,
                        "position": position,
                        "extraction": extraction_id,
                    },
                )
                position += 1
        _set_extraction(db, paper_id, "done", None)


def _drop_other_files(db: Connection, paper_id: UUID, sha256: str) -> None:
    """AI items from an earlier PDF of this paper point at pages of another file."""
    db.execute(
        """delete from extracted_items i
           where i.paper_id = %s and i.origin = 'ai' and not i.hidden
             and not exists (select 1 from extractions e
                             where e.id = i.extraction_id and e.sha256 = %s)""",
        [paper_id, sha256],
    )


def _wait_or_give_up(db: Connection, paper_id: UUID, waits: int, later: Later) -> None:
    if waits >= MAX_WAITS:
        _set_extraction(db, paper_id, "failed", GAVE_UP_WAITING)
        log.warning("Paper %s: gave up waiting for the AI service.", paper_id)
        return
    raise later


def _pages(db: Connection, sha256: str) -> list[str]:
    row = db.execute("select pages from paper_texts where sha256 = %s", [sha256]).fetchone()
    return [page["text"] for page in row[0]]


def _papers_this_month(db: Connection, owner_id: UUID) -> int:
    row = db.execute(
        """select coalesce(sum(papers), 0) from llm_usage
           where user_id = %s and month = date_trunc('month', now())::date""",
        [owner_id],
    ).fetchone()
    return int(row[0])


def _calls_today(db: Connection, now: datetime) -> int:
    midnight = datetime.combine(now.date(), datetime.min.time(), RESET_ZONE)
    return int(
        db.execute(
            "select count(*) from extractions where created_at >= %s", [midnight]
        ).fetchone()[0]
    )


def _add_usage(db: Connection, owner_id: UUID, papers: int, usage) -> None:
    db.execute(
        """insert into llm_usage (user_id, month, papers, input_tokens, output_tokens)
           values (%s, date_trunc('month', now())::date, %s, %s, %s)
           on conflict (user_id, month) do update
             set papers = llm_usage.papers + excluded.papers,
                 input_tokens = llm_usage.input_tokens + excluded.input_tokens,
                 output_tokens = llm_usage.output_tokens + excluded.output_tokens""",
        [owner_id, papers, *_tokens(usage)],
    )


def _tokens(usage) -> tuple[int, int]:
    return max(usage.input_tokens, 0), max(usage.output_tokens, 0)


def _set_extraction(db: Connection, paper_id: UUID, state: str, reason: str | None) -> None:
    db.execute(
        "update papers set extraction = %s, extraction_reason = %s where id = %s",
        [state, reason, paper_id],
    )
