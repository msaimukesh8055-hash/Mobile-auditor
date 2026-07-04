"""MODULE 5 — REPORT.  [SCAFFOLD — built later]

Contract:
    build_report(day, videos, estimate, db, cfg) -> str  (markdown path)

Writes daily markdown to output/ and prints a console summary: total est. time,
video count, junk ratio, top-3 junk channels, worst binge window, and 7-day
trend vs your own average. Persists the day's aggregate to SQLite so trends
survive across runs.
"""
from __future__ import annotations

from .db import Database
from .models import LedgerVideo


def build_report(day: str, videos: list[LedgerVideo], db: Database) -> str:
    raise NotImplementedError("Module 5 (report) is built after the estimator.")
