"""MODULE 2 — ENRICHER (YouTube Data API v3).  [SCAFFOLD — built next]

Contract:
    enrich(entries: list[WatchEntry], db: Database) -> dict[str, VideoMeta]

Batch-fetches category/duration/channel for the day's video IDs, 50 per
videos.list call, quota-aware, caching every result in SQLite (via Database)
so re-runs don't re-spend quota.
"""
from __future__ import annotations

from .db import Database
from .models import WatchEntry, VideoMeta


def enrich(entries: list[WatchEntry], db: Database) -> dict[str, VideoMeta]:
    raise NotImplementedError("Module 2 (enricher) is built after the scraper is verified.")
