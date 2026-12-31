"""Keep reports in a small database, so they survive a restart."""

import sqlite3
from contextlib import closing
from dataclasses import astuple, fields
from datetime import datetime, timedelta
from pathlib import Path
from threading import Lock

from core.models import Report

KEEP_FOR = timedelta(days=7)
KEEP_OUTBREAKS_FOR = timedelta(days=60)
COLUMNS = [field.name for field in fields(Report)]


class Store:
    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        self.version = 0  # goes up whenever the reports may have changed
        self._write = Lock()
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS reports (
                id TEXT PRIMARY KEY, source TEXT, source_type TEXT, kind TEXT, title TEXT,
                latitude REAL, longitude REAL, observed_at TEXT, url TEXT, summary TEXT,
                trust TEXT)""")
            # Databases made by an older version lack the newer columns.
            present = {row[1] for row in db.execute("PRAGMA table_info(reports)")}
            for column in COLUMNS:
                if column not in present:
                    db.execute(f"ALTER TABLE reports ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")
            db.execute("CREATE INDEX IF NOT EXISTS by_time ON reports (observed_at)")
            db.execute("CREATE TABLE IF NOT EXISTS successes (collector TEXT PRIMARY KEY, at TEXT)")

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=30)

    def save(self, collector: str, reports: list[Report], now: datetime) -> None:
        """Save a successful fetch, and forget old reports."""
        marks = ",".join("?" * len(COLUMNS))
        rows = [
            tuple(v.isoformat() if isinstance(v, datetime) else v for v in astuple(report))
            for report in reports
        ]
        with self._write, closing(self._connect()) as db, db:
            db.executemany(
                f"INSERT OR REPLACE INTO reports ({','.join(COLUMNS)}) VALUES ({marks})", rows)
            db.execute("INSERT OR REPLACE INTO successes VALUES (?, ?)", (collector, now.isoformat()))
            db.execute(
                "DELETE FROM reports WHERE observed_at < CASE kind WHEN 'outbreak' THEN ? ELSE ? END",
                ((now - KEEP_OUTBREAKS_FOR).isoformat(), (now - KEEP_FOR).isoformat()))
            self.version += 1

    def since(self, moment: datetime, outbreaks_since: datetime | None = None) -> list[Report]:
        """Reports since a moment. Outbreaks last longer, so they can go further back."""
        with closing(self._connect()) as db:
            rows = db.execute(
                f"SELECT {','.join(COLUMNS)} FROM reports "
                "WHERE observed_at >= CASE kind WHEN 'outbreak' THEN ? ELSE ? END",
                ((outbreaks_since or moment).isoformat(), moment.isoformat())).fetchall()
        reports = []
        for row in rows:
            values = dict(zip(COLUMNS, row))
            values["observed_at"] = datetime.fromisoformat(values["observed_at"])
            reports.append(Report(**values))
        return reports

    def last_success(self, collector: str) -> datetime | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT at FROM successes WHERE collector = ?", (collector,)).fetchone()
        return datetime.fromisoformat(row[0]) if row else None
