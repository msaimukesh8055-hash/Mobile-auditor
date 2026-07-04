"""Entry point for the nightly run (invoked by Windows Task Scheduler).

Usage:
    python scripts/run_pipeline.py
"""
import sys
from pathlib import Path

# Make `src` importable when run as a bare script.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.pipeline import run  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(run())
