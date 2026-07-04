"""MODULE 4 — TIME ESTIMATOR.  [SCAFFOLD — built later]

Contract:
    estimate(videos, cfg) -> EstimateResult  (total minutes, sessions, binges)

Session-gap analysis: a gap > session_gap_minutes starts a new session. Result
is always labelled an ESTIMATE in the report.

Note: YouTube's history DOM does not expose per-video clock times, so when
watched_at is None we fall back to summing durations in DOM order. A Google
Takeout source *does* carry timestamps and unlocks true session-gap analysis —
another reason the scraper is swappable.
"""
from __future__ import annotations

from .models import LedgerVideo


def estimate(videos: list[LedgerVideo]):
    raise NotImplementedError("Module 4 (estimator) is built after the classifier.")
