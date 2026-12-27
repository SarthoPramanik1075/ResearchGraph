"""Limits on AI extraction, shared by the API and the worker. See docs/DECISIONS.md.

Both can be changed in .env without changing code, for example when the AI service's
free tier changes.
"""

import os


def papers_per_month() -> int:
    """Papers one user may have extracted per calendar month."""
    return int(os.environ.get("EXTRACTIONS_PER_MONTH", "20"))


def ai_calls_per_day() -> int:
    """AI calls per day for the whole site: the free tier's daily limit is per project,
    shared by all users. It resets at midnight Pacific time."""
    return int(os.environ.get("AI_CALLS_PER_DAY", "20"))
