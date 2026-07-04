"""MODULE 6 (orchestration) — run the whole pipeline.  [SCAFFOLD — grows per module]

Resilience rule: if any module fails, keep going and still produce a report from
whatever data exists, noting what failed. Right now only the scraper is wired in;
each subsequent module gets added here as it's built and verified.
"""
from __future__ import annotations

import sys
from datetime import date

from .scraper import scrape_history, ScraperError


def run() -> int:
    day = date.today().isoformat()
    failures: list[str] = []

    # --- Module 1: SCRAPER ---------------------------------------------------
    entries = []
    try:
        entries = scrape_history()
        print(f"[pipeline] scraper: {len(entries)} videos for {day}")
    except ScraperError as e:
        failures.append(f"scraper: {e}")
        print(f"[pipeline] scraper FAILED: {e}", file=sys.stderr)

    # --- Modules 2-5 wired in as they are built ------------------------------
    # enrich -> classify -> estimate -> report

    if failures:
        print("\n[pipeline] completed with failures:")
        for f in failures:
            print(f"  - {f}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(run())
