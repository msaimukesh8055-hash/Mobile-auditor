"""SQLite persistence: enrichment cache (module 2) + daily aggregates (module 5).

Single small wrapper so quota-cached metadata and trend history live in one DB
file. The file is gitignored (contains your viewing data).
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional

from .models import VideoMeta

SCHEMA = """
CREATE TABLE IF NOT EXISTS video_meta (
    video_id         TEXT PRIMARY KEY,
    title            TEXT,
    channel          TEXT,
    category_id      TEXT,
    category_name    TEXT,
    duration_seconds INTEGER,
    fetched_at       TEXT
);

CREATE TABLE IF NOT EXISTS daily_aggregate (
    day               TEXT PRIMARY KEY,   -- YYYY-MM-DD
    est_minutes       REAL,
    video_count       INTEGER,
    junk_count        INTEGER,
    useful_count      INTEGER,
    neutral_count     INTEGER,
    junk_ratio        REAL,
    created_at        TEXT
);
"""


class Database:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with self._conn() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    # -- enrichment cache ----------------------------------------------------
    def get_meta(self, video_id: str) -> Optional[VideoMeta]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM video_meta WHERE video_id = ?", (video_id,)
            ).fetchone()
        if not row:
            return None
        return VideoMeta(**dict(row))

    def upsert_meta(self, meta: VideoMeta) -> None:
        with self._conn() as conn:
            conn.execute(
                """INSERT INTO video_meta
                   (video_id, title, channel, category_id, category_name,
                    duration_seconds, fetched_at)
                   VALUES (?,?,?,?,?,?,?)
                   ON CONFLICT(video_id) DO UPDATE SET
                     title=excluded.title, channel=excluded.channel,
                     category_id=excluded.category_id,
                     category_name=excluded.category_name,
                     duration_seconds=excluded.duration_seconds,
                     fetched_at=excluded.fetched_at""",
                (meta.video_id, meta.title, meta.channel, meta.category_id,
                 meta.category_name, meta.duration_seconds, meta.fetched_at),
            )

    # -- daily aggregates / trends ------------------------------------------
    def upsert_aggregate(self, day: str, **cols) -> None:
        cols = {"day": day, **cols}
        keys = ",".join(cols)
        qs = ",".join("?" for _ in cols)
        updates = ",".join(f"{k}=excluded.{k}" for k in cols if k != "day")
        with self._conn() as conn:
            conn.execute(
                f"INSERT INTO daily_aggregate ({keys}) VALUES ({qs}) "
                f"ON CONFLICT(day) DO UPDATE SET {updates}",
                tuple(cols.values()),
            )

    def recent_aggregates(self, limit: int = 7) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM daily_aggregate ORDER BY day DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]
