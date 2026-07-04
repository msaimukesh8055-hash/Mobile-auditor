"""MODULE 3 — CLASSIFIER (Anthropic claude-haiku).  [SCAFFOLD — built later]

Contract:
    classify(videos, rubric, cfg) -> tuple[dict[str, Classification], UsageStats]

One API call per day. Sends every video (title + channel + category) and the
rubric from config.yaml, gets back strict JSON labelling each USEFUL/NEUTRAL/
JUNK, validates it, and reports token usage + cost.
"""
from __future__ import annotations

from .models import LedgerVideo, Classification


def classify(videos: list[LedgerVideo]):
    raise NotImplementedError("Module 3 (classifier) is built after the enricher.")
