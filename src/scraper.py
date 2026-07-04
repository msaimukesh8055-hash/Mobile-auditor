"""MODULE 1 — SCRAPER (the fragile, swappable part).

Opens youtube.com/feed/history in a persistent Chrome profile (so you're already
logged in), scrolls to load the target date section(s), and extracts one
WatchEntry per video: video_id, title, channel, is_short.

Design contract: this module's ONLY output is a list[WatchEntry] (see models.py).
A future Google Takeout parser can replace it wholesale without touching any
other module. All CSS selectors live in selectors.yaml, not here.

Failure policy: NEVER crash the pipeline. Login/verification walls or broken
selectors raise ScraperError, which the orchestrator catches so the report can
still be generated from whatever else exists.
"""
from __future__ import annotations

import re
import sys
from typing import Any
from urllib.parse import urlparse, parse_qs

from .config import load_config, load_selectors, resolve_path
from .models import WatchEntry


class ScraperError(RuntimeError):
    """Raised on login walls, missing selectors, or navigation failure."""


class ScraperLoginError(ScraperError):
    """Specifically: not logged in / verification challenge detected."""


def _extract_video_id(href: str | None) -> str | None:
    """Pull the 11-char video id from a /watch?v= or /shorts/ URL."""
    if not href:
        return None
    try:
        parsed = urlparse(href)
    except ValueError:
        return None
    if parsed.path.startswith("/shorts/"):
        vid = parsed.path.split("/shorts/", 1)[1].split("/")[0]
        return vid or None
    qs = parse_qs(parsed.query)
    if "v" in qs and qs["v"]:
        return qs["v"][0]
    # bare "/VIDEOID" fallback
    m = re.match(r"^/([\w-]{11})$", parsed.path)
    return m.group(1) if m else None


# JavaScript run inside the page to harvest entries. Selectors are injected from
# selectors.yaml so this file never hard-codes YouTube markup.
_HARVEST_JS = r"""
(sel) => {
  const out = [];
  const sections = document.querySelectorAll(sel.section);
  sections.forEach((section) => {
    const titleEl = section.querySelector(sel.section_title);
    const sectionLabel = titleEl ? titleEl.textContent.trim() : "";
    const items = section.querySelectorAll(sel.video_item);
    items.forEach((item) => {
      const linkEl = item.querySelector(sel.fields.link);
      const titleNode = item.querySelector(sel.fields.title);
      const channelEl = item.querySelector(sel.fields.channel);
      const href = linkEl ? linkEl.getAttribute("href") : null;
      const isShortByUrl = href ? href.includes("/shorts/") : false;
      const isShortByBadge = !!item.querySelector(sel.fields.shorts_badge);
      out.push({
        href: href,
        title: titleNode ? titleNode.textContent.trim()
                         : (linkEl ? linkEl.getAttribute("title") : ""),
        channel: channelEl ? channelEl.textContent.trim() : "",
        section: sectionLabel,
        is_short: isShortByUrl || isShortByBadge,
      });
    });
  });
  return out;
}
"""


def _detect_login_wall(page, selectors: dict[str, Any]) -> bool:
    for css in selectors.get("login_walls", []):
        try:
            if page.locator(css).count() > 0:
                return True
        except Exception:
            # A malformed selector shouldn't be treated as "logged in"; skip it.
            continue
    return False


def scrape_history() -> list[WatchEntry]:
    """Scrape today's watch history. Returns list[WatchEntry] (possibly empty)."""
    # Import here so the rest of the pipeline can run even if Playwright isn't
    # installed (e.g. a report-only re-run on a machine without browsers).
    try:
        from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
    except ImportError as e:  # pragma: no cover
        raise ScraperError(
            "Playwright not installed. Run: pip install -r requirements.txt "
            "&& playwright install chromium"
        ) from e

    cfg = load_config()["scraper"]
    selectors = load_selectors()

    profile_dir = resolve_path(cfg["profile_dir"])
    profile_dir.mkdir(parents=True, exist_ok=True)
    target_sections = {s.lower() for s in cfg.get("target_sections", ["Today"])}

    launch_kwargs: dict[str, Any] = {
        "user_data_dir": str(profile_dir),
        "headless": cfg.get("headless", False),
    }
    channel = cfg.get("browser_channel") or ""
    if channel:
        launch_kwargs["channel"] = channel

    entries: list[WatchEntry] = []
    with sync_playwright() as pw:
        try:
            ctx = pw.chromium.launch_persistent_context(**launch_kwargs)
        except Exception as e:
            raise ScraperError(
                f"Could not launch browser (channel='{channel}', "
                f"profile='{profile_dir}'). Is Chrome installed and fully closed? "
                f"Underlying error: {e}"
            ) from e

        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.set_default_timeout(cfg.get("nav_timeout_ms", 30000))
            try:
                page.goto(cfg["history_url"], wait_until="domcontentloaded")
            except PWTimeout as e:
                raise ScraperError(f"Timed out loading {cfg['history_url']}") from e

            if _detect_login_wall(page, selectors):
                raise ScraperLoginError(
                    "Not logged in / verification wall detected. Open the browser "
                    "window, sign into your Google account once (this persists in "
                    f"{profile_dir}), then re-run."
                )

            # Wait for the feed to render before scraping.
            try:
                page.wait_for_selector(
                    selectors["history_ready"],
                    timeout=cfg.get("nav_timeout_ms", 30000),
                )
            except PWTimeout as e:
                raise ScraperError(
                    "History feed did not render — selectors.yaml 'history_ready' "
                    "may be stale, or a login/consent wall is present."
                ) from e

            _scroll_until_loaded(page, selectors, cfg, target_sections)

            try:
                raw = page.evaluate(_HARVEST_JS, selectors)
            except Exception as e:
                raise ScraperError(
                    "Extraction failed — a selector in selectors.yaml is likely "
                    f"stale. See CLAUDE.md 'Fixing broken selectors'. ({e})"
                ) from e

            entries = _to_entries(raw, target_sections)
            if not entries:
                raise ScraperError(
                    "Loaded the page but extracted 0 videos. Either you watched "
                    "nothing in the target section today, or selectors.yaml is "
                    "stale (check 'video_item' / 'fields.*')."
                )
        finally:
            ctx.close()

    return entries


def _scroll_until_loaded(page, selectors, cfg, target_sections) -> None:
    """Scroll down until no new items load or we hit a non-target date section."""
    max_scrolls = cfg.get("max_scrolls", 40)
    pause = cfg.get("scroll_pause_ms", 900)
    last_count = -1
    item_sel = selectors["video_item"]

    for _ in range(max_scrolls):
        count = page.locator(item_sel).count()
        # Stop once we've scrolled past the target sections into older dates.
        try:
            labels = page.evaluate(
                "(s) => Array.from(document.querySelectorAll(s.section_title))"
                ".map(e => e.textContent.trim().toLowerCase())",
                selectors,
            )
        except Exception:
            labels = []
        beyond_target = any(
            lbl and lbl not in target_sections for lbl in labels
        ) and any(lbl in target_sections for lbl in labels)
        if beyond_target:
            break
        if count == last_count and count > 0:
            break  # no new items loaded → reached the end
        last_count = count
        page.mouse.wheel(0, 20000)
        page.wait_for_timeout(pause)


def _to_entries(raw: list[dict], target_sections: set[str]) -> list[WatchEntry]:
    entries: list[WatchEntry] = []
    seen: set[str] = set()
    pos = 0
    for row in raw:
        section = (row.get("section") or "").strip()
        if target_sections and section.lower() not in target_sections:
            continue
        vid = _extract_video_id(row.get("href"))
        if not vid or vid in seen:
            continue  # skip un-parseable rows and de-dupe re-watches within a day
        seen.add(vid)
        entries.append(
            WatchEntry(
                video_id=vid,
                title=row.get("title") or "",
                channel=row.get("channel") or "",
                is_short=bool(row.get("is_short")),
                section=section or "Today",
                position=pos,
            )
        )
        pos += 1
    return entries


def main() -> int:
    """CLI: python -m src.scraper — prints what it captured (for verification)."""
    try:
        entries = scrape_history()
    except ScraperLoginError as e:
        print(f"[scraper] LOGIN REQUIRED: {e}", file=sys.stderr)
        return 2
    except ScraperError as e:
        print(f"[scraper] ERROR: {e}", file=sys.stderr)
        return 1

    shorts = sum(1 for e in entries if e.is_short)
    print(f"\n[scraper] Captured {len(entries)} videos today "
          f"({shorts} Shorts, {len(entries) - shorts} regular):\n")
    for e in entries:
        kind = "SHORT" if e.is_short else "video"
        print(f"  {e.position:>2}. [{kind:5}] {e.title[:60]:60}  — {e.channel}  "
              f"({e.video_id})")
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
