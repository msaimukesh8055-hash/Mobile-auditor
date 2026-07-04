"""Shared data structures — the *contract* between modules.

Keeping these dataclasses stable is what makes the SCRAPER swappable. A future
Google Takeout parser only has to emit a list[WatchEntry]; nothing downstream
(enricher, classifier, estimator, report) needs to know where the data came
from.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Optional


@dataclass
class WatchEntry:
    """One watched video as observed by a data source (scraper or Takeout).

    This is the *raw* record. Enrichment/classification results are attached
    later as separate objects keyed by ``video_id`` so sources stay dumb.
    """
    video_id: str
    title: str
    channel: str
    is_short: bool
    # Date-section label as shown by the source ("Today", "Yesterday", ...).
    section: str = "Today"
    # Order within the day's history, 0 = most recent. Sequence is reliable even
    # when clock times are not (YouTube's history DOM omits time-of-day).
    position: int = 0
    # Clock time IF the source provides it (Takeout does; the scraper usually
    # does not). Left None when unknown — the estimator handles both cases.
    watched_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        if self.watched_at is not None:
            d["watched_at"] = self.watched_at.isoformat()
        return d


@dataclass
class VideoMeta:
    """Metadata fetched from the YouTube Data API v3 (module 2)."""
    video_id: str
    title: str
    channel: str
    category_id: Optional[str] = None
    category_name: Optional[str] = None
    duration_seconds: Optional[int] = None
    fetched_at: Optional[str] = None


@dataclass
class Classification:
    """Result of the daily classifier call (module 3)."""
    video_id: str
    label: str           # "USEFUL" | "NEUTRAL" | "JUNK"
    reason: str = ""


@dataclass
class LedgerVideo:
    """Fully-assembled per-video record used by estimator + report."""
    entry: WatchEntry
    meta: Optional[VideoMeta] = None
    classification: Optional[Classification] = None

    @property
    def video_id(self) -> str:
        return self.entry.video_id

    @property
    def duration_seconds(self) -> int:
        return (self.meta.duration_seconds if self.meta and self.meta.duration_seconds else 0)

    @property
    def label(self) -> str:
        return self.classification.label if self.classification else "NEUTRAL"
