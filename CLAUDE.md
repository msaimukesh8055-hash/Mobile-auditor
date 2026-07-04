# YouTube Ledger — architecture & maintenance guide

A personal, nightly monitor of your YouTube watch time and content quality.
Scrapes today's watch history, enriches it via the YouTube Data API, classifies
each video (USEFUL / NEUTRAL / JUNK) with Claude, estimates watch time, and
writes a daily markdown report with 7-day trends.

## Design principle: the scraper is swappable

The scraper is the fragile part (it depends on YouTube's HTML, which changes).
Everything is built so it can be replaced by a **Google Takeout history parser**
without touching any other module. The trick: the scraper's *only* output is a
`list[WatchEntry]` (see `src/models.py`). As long as a new source emits the same
dataclass, the rest of the pipeline is unaffected.

```
                 ┌─────────────────────────────────────────────┐
                 │  data source  (SWAPPABLE)                    │
                 │  • scraper.py  (Playwright + Chrome)         │
                 │  • [future] takeout.py  (JSON parser)        │
                 └──────────────────┬──────────────────────────┘
                                    │  list[WatchEntry]
                                    ▼
  ┌──────────┐   VideoMeta   ┌──────────┐  Classification  ┌──────────┐
  │ enricher │──────────────▶│classifier│─────────────────▶│estimator │
  │ (YT API) │   (cached in  │ (Claude) │                  │(sessions)│
  └──────────┘    SQLite)    └──────────┘                  └────┬─────┘
                                                                │
                                                                ▼
                                                         ┌────────────┐
                                                         │   report   │
                                                         │ md + trends│
                                                         └────────────┘
```

## Module map

| # | Module            | File                | Output contract                          |
|---|-------------------|---------------------|------------------------------------------|
| 1 | Scraper           | `src/scraper.py`    | `list[WatchEntry]`                       |
| 2 | Enricher          | `src/enricher.py`   | `dict[video_id -> VideoMeta]` (cached)   |
| 3 | Classifier        | `src/classifier.py` | `dict[video_id -> Classification]`       |
| 4 | Time estimator    | `src/estimator.py`  | total minutes + sessions + binge windows |
| 5 | Report            | `src/report.py`     | markdown file + console summary          |
| 6 | Scheduler/orchestr.| `src/pipeline.py`, `scripts/` | nightly run, fault-tolerant   |

Shared plumbing: `src/models.py` (dataclasses = the inter-module contract),
`src/config.py` (config + secrets), `src/db.py` (SQLite cache + trend history).

## Data flow

1. **Scraper** loads `youtube.com/feed/history` in a persistent Chrome profile,
   scrolls the "Today" section, and returns one `WatchEntry` per video
   (id, title, channel, is_short).
2. **Enricher** batches the day's video IDs (50/call) to YouTube Data API v3 for
   category + duration + channel, caching each in SQLite so re-runs cost 0 quota.
3. **Classifier** sends all of the day's videos + the rubric (`config.yaml`) to
   Claude in one call, gets strict JSON labels back, validates, logs cost.
4. **Estimator** groups videos into sessions (gap > 30 min = new session) and
   sums durations → an *estimated* daily watch time + worst binge window.
5. **Report** writes `output/YYYY-MM-DD.md`, prints a console summary, and stores
   the day's aggregate in SQLite for the 7-day trend.
6. **Orchestrator** (`pipeline.py`) runs all of the above; if any module fails it
   continues and still produces a report noting the failure. `scripts/setup_scheduler.ps1`
   registers the nightly 10 PM Windows task.

## Configuration & secrets

- `config.yaml` — all tunables (selectors path, batch sizes, rubric, session gap…). **No secrets.**
- `selectors.yaml` — every CSS selector the scraper uses (see below).
- `.env` — secrets only (`YOUTUBE_API_KEY`, `ANTHROPIC_API_KEY`). Gitignored. Copy from `.env.example`.
- `data/ledger.sqlite` — cache + trends. Gitignored.

## Setup (Windows, one time)

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium        # only needed if browser_channel is blank
copy .env.example .env             # then edit .env with your keys
```

## Running

```powershell
python -m src.scraper              # module 1 only — prints what it captured
python scripts/run_pipeline.py     # full nightly run
```

## Fixing broken selectors (the #1 maintenance task)

**Symptom:** the scraper prints `extracted 0 videos` or `selectors failed`.
**Cause:** YouTube changed its markup. **Fix `selectors.yaml` only — no code.**

1. Open <https://www.youtube.com/feed/history> in Chrome, press **F12**.
2. Right-click one video row → **Inspect**. Find the repeating element that wraps
   a single video (today: `ytd-video-renderer`). Update `video_item`.
3. Inside that element, inspect the title link, channel link, and thumbnail link;
   update `fields.link`, `fields.title`, `fields.channel`.
4. Date headers ("Today"/"Yesterday") live in `ytd-item-section-renderer` →
   `#title`. Update `section` / `section_title` if grouping changed.
5. Re-run `python -m src.scraper`; it prints exactly what it found so you can
   confirm the fix.

If YouTube adds a hard login/verification wall, `login_walls` selectors make the
scraper exit with a clear message instead of scraping garbage — add the new wall
selector there.

## Known limitations

- **No clock timestamps:** YouTube's history DOM groups by date only, not
  time-of-day, so the estimator works from DOM order + durations, not real
  timestamps. Watch time is therefore an **estimate**. Switching the source to
  Google Takeout (which carries timestamps) makes session-gap analysis exact.
- **Phone-watched videos** appear in history only if watch history is enabled and
  synced to your account — verify this after the first scraper run.
